"""Guardian Fix 1.0: scoped cgroup-v2 execution; no CFD entry point.

All timeouts are finite. Only this instance's freshly created leaf is modified.
The ordinary-user delegated parent is never configured or recursively removed.
RSS/disk are sampled safety guards, not continuous hard-limit guarantees.
"""
import csv
import ctypes
import errno
import json
import mmap
import os
import re
import resource
import select
import signal
import struct
import subprocess
import time
import traceback
import uuid
from pathlib import Path

from safe_workspace import disk_bytes

VERSION = 'GUARDIAN_FIX_01_1.0.0'
GIB = 1024**3
MIB = 1024**2
DELEGATED_ROOT = Path('/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service')


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def rss_cpu(pid):
    try:
        fields = Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()
        return int(fields[21])*os.sysconf('SC_PAGE_SIZE'), (int(fields[11])+int(fields[12]))/os.sysconf('SC_CLK_TCK')
    except FileNotFoundError:
        return 0, 0.0


def _atomic_json(path, value):
    temporary = path.with_name(path.name+'.tmp.'+uuid.uuid4().hex)
    with temporary.open('x') as stream:
        json.dump(value,stream,indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary,path)


class StageFailure(RuntimeError):
    def __init__(self, report):
        super().__init__(report['status']+': '+str(report.get('error')))
        self.report = report


class Guardian:
    def __init__(self, root, suffix, deadline, memory_max=4*GIB-64*MIB,
                 rss_guard=4*GIB-256*MIB, cleanup_timeout=3.0, sample_interval=.05,
                 cpu_max='800000 100000'):
        require(os.geteuid()==1000, 'Only ordinary user mr_viet is permitted')
        require(re.fullmatch(r'[A-Za-z0-9_]{1,64}',suffix) is not None, 'Invalid cgroup suffix')
        require(0 < cleanup_timeout <= 10 and .01 <= sample_interval <= 1, 'Invalid timing limits')
        require(0 < memory_max <= 4*GIB and 0 < rss_guard <= 4*GIB, 'Invalid RAM limits')
        self.root = Path(os.path.abspath(root))
        require(self.root.resolve(strict=True)==self.root and self.root.is_dir(), 'Unsafe workspace root')
        disk_bytes(self.root)  # Fail before creating a cgroup or starting a child.
        (self.root/'EVIDENCE/guardian').mkdir(parents=True,exist_ok=True)
        self.group = DELEGATED_ROOT / ('micromixer_'+suffix)
        self.deadline = float(deadline)
        self._deadline_mono = time.monotonic()+max(0.,self.deadline-time.time())
        require(time.monotonic() < self._deadline_mono,'Budget expired')
        self.cleanup_timeout = cleanup_timeout
        self.sample_interval = sample_interval
        self.rss_guard = rss_guard
        self.events = []
        self._tracked_descendants = set()
        self._owned = False
        self._closed = False
        self.close_report = None
        self.watchdog = None
        self._cgfd = None
        self.initial_parent_limits = {n:(DELEGATED_ROOT/n).read_text() for n in
            ('cgroup.subtree_control','cpu.max','memory.max') if (DELEGATED_ROOT/n).exists()}
        # mkdir is exclusive: never adopt, kill or remove an existing leaf.
        self.group.mkdir(mode=0o700)
        self._owned = True
        try:
            self._cgfd = os.open(self.group,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            self._identity = (os.fstat(self._cgfd).st_dev,os.fstat(self._cgfd).st_ino)
            self.settings = {'memory.max':str(memory_max),'memory.swap.max':'0',
                'memory.oom.group':'1','pids.max':'128','cpu.max':cpu_max}
            for name,value in self.settings.items():
                self._write(name,value)
            require((self.group/'cgroup.kill').exists(),'Atomic cgroup.kill unavailable')
            # Adopt only orphaned descendants of this monitor. Reaping below is
            # restricted to PIDs actually observed in our owned cgroup.
            require(ctypes.CDLL(None).prctl(36,1,0,0,0)==0,'Cannot enable child subreaper')
            self.pipe_read,self.pipe_write=os.pipe()
            self.event_read,self.event_write=os.pipe()
            os.set_blocking(self.event_read,False)
            self.peaks=mmap.mmap(-1,16)
            self.peaks[:]=struct.pack('QQ',0,0)
            self.supervisor_pid=os.getpid()
            self.watchdog=os.fork()
            if self.watchdog==0:
                os.close(self.pipe_write)
                os.close(self.event_read)
                self._watchdog()
            os.close(self.pipe_read)
            os.close(self.event_write)
        except BaseException:
            if self._cgfd is not None:
                os.close(self._cgfd)
                self._cgfd=None
            self.group.rmdir()
            self._owned=False
            raise

    def _read(self,name):
        fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=self._cgfd)
        try:
            with os.fdopen(fd) as stream:
                return stream.read()
        except BaseException:
            raise

    def _write(self,name,value):
        fd=os.open(name,os.O_WRONLY|os.O_NOFOLLOW,dir_fd=self._cgfd)
        with os.fdopen(fd,'w') as stream:
            stream.write(value)

    def _owned_identity(self):
        require(self._owned and self._cgfd is not None,'No owned cgroup')
        current=self.group.lstat()
        require((current.st_dev,current.st_ino)==self._identity,'Cgroup ownership identity changed')

    def pids(self):
        return [int(x) for x in self._read('cgroup.procs').split()]

    def populated(self):
        return dict(line.split() for line in self._read('cgroup.events').splitlines()).get('populated')=='1'

    def kill(self):
        self._owned_identity()
        self._tracked_descendants.update(self.pids())
        self._write('cgroup.kill','1')

    def cpu_seconds(self):
        return int(dict(line.split() for line in self._read('cpu.stat').splitlines())['usage_usec'])/1e6

    def _reap_adopted(self, exclude=()):
        for pid in self._tracked_descendants-set(exclude)-{self.watchdog}:
            try:
                os.waitpid(pid,os.WNOHANG)
            except (ChildProcessError,ProcessLookupError):
                pass

    def _empty(self,timeout,exclude=()):
        end=time.monotonic()+timeout
        while True:
            self._reap_adopted(exclude)
            if not self.populated() and not self.pids():
                return True
            if time.monotonic()>=end:
                return False
            self.kill()
            time.sleep(.02)

    def _remove(self,timeout):
        end=time.monotonic()+timeout
        while True:
            self._owned_identity()
            require(not self.populated() and not self.pids(),'Refuse to remove populated cgroup')
            try:
                self.group.rmdir()
                self._owned=False
                return
            except OSError as error:
                if error.errno not in (errno.EBUSY,errno.ENOTEMPTY) or time.monotonic()>=end:
                    raise
                time.sleep(.02)

    def _watchdog(self):
        active=None
        buffer=b''
        try:
            while True:
                ready,_,_=select.select([self.pipe_read],[],[],.05)
                if ready:
                    data=os.read(self.pipe_read,4096)
                    if not data:
                        self.kill()
                        empty=self._empty(self.cleanup_timeout)
                        result={'reason':'SUPERVISOR_PIPE_EOF','owned_group':str(self.group),
                            'group_empty':empty,'parent_exit_code':None,'status':'UNKNOWN_PARENT_EXIT',
                            'CFD_calls':0}
                        if empty:
                            self._remove(self.cleanup_timeout)
                        result['group_removed']=not self.group.exists()
                        _atomic_json(self.root/'EVIDENCE/guardian'/('watchdog_orphan_'+self.group.name+'.json'),result)
                        os._exit(0 if empty else 1)
                    buffer+=data
                    while b'\n' in buffer:
                        line,buffer=buffer.split(b'\n',1)
                        if line==b'DONE':
                            os._exit(0)
                        active=None if line==b'IDLE' else float(line)
                if active is None:
                    continue
                pids=self.pids()
                rss=sum(rss_cpu(pid)[0] for pid in set(pids+[self.supervisor_pid,os.getpid()]))
                memory=int(self._read('memory.current'))
                old_rss,old_memory=struct.unpack('QQ',self.peaks[:])
                self.peaks[:]=struct.pack('QQ',max(old_rss,rss),max(old_memory,memory))
                reason=None
                if time.monotonic()>=min(active,self._deadline_mono):
                    reason='WALL_TIME_LIMIT'
                elif pids and rss>=self.rss_guard:
                    reason='RSS_SAFETY_GUARD'
                if reason:
                    self.kill()
                    os.write(self.event_write,(reason+'\n').encode())
                    active=None
        except BaseException:
            try:
                self.kill()
                os.write(self.event_write,b'WATCHDOG_FAILURE\n')
            finally:
                os._exit(1)

    def _telemetry(self):
        pids=self.pids()
        self._tracked_descendants.update(pids)
        return {'rss':sum(rss_cpu(pid)[0] for pid in set(pids+[os.getpid(),self.watchdog])),
                'memory':int(self._read('memory.current')),'disk':disk_bytes(self.root),
                'cpu':self.cpu_seconds(),'pids':pids}

    def launch(self,command,*,name,cwd=None,env=None,deadline=None,disk_guard=int(1.5*GIB)):
        require(not self._closed,'Guardian closed')
        require(re.fullmatch(r'[A-Za-z0-9_]{1,80}',name) is not None,'Invalid stage name')
        require(not self.populated() and not self.pids(),'Previous stage has descendants')
        require(0 < disk_guard <= 4*GIB,'Invalid disk guard')
        end=min(self._deadline_mono,time.monotonic()+max(0.,(self.deadline if deadline is None else deadline)-time.time()))
        require(time.monotonic()<end,'Budget expired before stage')
        working=Path(cwd or self.root).resolve(strict=True)
        require(working.is_relative_to(self.root),'Working directory outside workspace')
        artifacts=self.root/'EVIDENCE/guardian'/name
        artifacts.parent.mkdir(parents=True,exist_ok=True)
        artifacts.mkdir(mode=0o700)  # Exclusive reservation: no artifact reuse.
        report={'version':VERSION,'name':name,'command':list(command),'cwd':str(working),
            'status':'STARTING','exit_code':None,'exit_status':'UNKNOWN','stop_reason':None,
            'error':None,'cleanup_errors':[],'telemetry_complete':False,'sample_count':0,
            'artifacts':{'stdout':str((artifacts/'stdout.log').relative_to(self.root)),
                         'resources':str((artifacts/'resources.csv').relative_to(self.root)),
                         'report':str((artifacts/'report.json').relative_to(self.root))}}
        _atomic_json(artifacts/'report.json',report)
        process=None
        error=None
        start=time.monotonic()
        initial_cpu=None
        before={}
        peak_rss=peak_memory=peak_disk=0
        try:
            initial_cpu=self.cpu_seconds()
            before=dict(line.split() for line in self._read('memory.events').splitlines())
            require(disk_bytes(self.root)<disk_guard,'Disk guard already exceeded before child launch')
            self.peaks[:]=struct.pack('QQ',0,0)
            try:
                os.read(self.event_read,4096)
            except BlockingIOError:
                pass
            os.write(self.pipe_write,(str(end)+'\n').encode())
            parent=os.getpid()

            def enter():
                os.setsid()
                self._write('cgroup.procs',str(os.getpid()))
                os.close(self._cgfd)
                resource.setrlimit(resource.RLIMIT_CORE,(0,0))
                resource.setrlimit(resource.RLIMIT_FSIZE,(128*MIB,128*MIB))
                require(os.geteuid()==1000,'Privilege changes forbidden')
                require(ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0,'PDEATHSIG failed')
                if os.getppid()!=parent:
                    os.kill(os.getpid(),signal.SIGKILL)

            with (artifacts/'stdout.log').open('xb') as log, (artifacts/'resources.csv').open('x',newline='') as stream:
                writer=csv.writer(stream)
                writer.writerow(['elapsed_s','cgroup_CPU_s','aggregate_RSS_bytes_including_supervisors',
                                 'cgroup_memory_current_bytes','workspace_bytes','task_pids'])
                stream.flush()
                process=subprocess.Popen(command,cwd=working,env=env,stdout=log,stderr=subprocess.STDOUT,
                                         preexec_fn=enter,pass_fds=(self._cgfd,))
                report['pid']=process.pid
                report['status']='RUNNING'
                _atomic_json(artifacts/'report.json',report)
                while True:
                    now=time.monotonic()
                    values=self._telemetry()
                    peak_rss=max(peak_rss,values['rss'])
                    peak_memory=max(peak_memory,values['memory'])
                    peak_disk=max(peak_disk,values['disk'])
                    writer.writerow([now-start,values['cpu']-initial_cpu,values['rss'],values['memory'],values['disk'],len(values['pids'])])
                    stream.flush()
                    report['sample_count']+=1
                    reason=None
                    if now>=end:
                        reason='WALL_TIME_LIMIT'
                    elif values['rss']>=self.rss_guard:
                        reason='RSS_SAFETY_GUARD'
                    elif values['disk']>=disk_guard:
                        reason='DISK_SAFETY_GUARD'
                    try:
                        messages=os.read(self.event_read,4096).decode().splitlines()
                        if messages:
                            reason=reason or messages[-1]
                    except BlockingIOError:
                        pass
                    state=os.waitid(os.P_PID,self.watchdog,os.WEXITED|os.WNOHANG|os.WNOWAIT)
                    if state is not None:
                        reason=reason or 'WATCHDOG_DIED'
                    if reason:
                        report['stop_reason']=report['stop_reason'] or reason
                        self.kill()
                    code=process.poll()
                    if code is not None:
                        if self.populated():
                            report['stop_reason']=report['stop_reason'] or 'DESCENDANTS_REMAIN_AFTER_PARENT_EXIT'
                            self.kill()
                        report['telemetry_complete']=True
                        break
                    time.sleep(self.sample_interval)
        except BaseException as caught:
            error=caught
            report['error']={'type':type(caught).__name__,'message':str(caught),'traceback':traceback.format_exc()}
            report['stop_reason']=report['stop_reason'] or 'MONITOR_EXCEPTION'
        finally:
            # Every path, including telemetry/KeyboardInterrupt/Popen errors,
            # terminates only our group, reaps the actual Popen child, and saves
            # available evidence. A real -9 is used only when wait() returns it.
            try:
                if error is not None or report['stop_reason'] is not None or self.populated():
                    self.kill()
            except BaseException as caught:
                report['cleanup_errors'].append('kill: '+repr(caught))
            if process is not None:
                try:
                    report['exit_code']=process.wait(timeout=self.cleanup_timeout)
                    report['exit_status']='REAPED'
                except BaseException as caught:
                    report['exit_code']=None
                    report['exit_status']='UNKNOWN'
                    report['cleanup_errors'].append('wait: '+repr(caught))
            try:
                empty=self._empty(self.cleanup_timeout,exclude=(() if process is None else (process.pid,)))
                report['group_empty']=empty
                report['remaining_processes']=self.pids()
                if not empty:
                    report['cleanup_errors'].append('cgroup did not become empty within timeout')
                after=dict(line.split() for line in self._read('memory.events').splitlines())
                report['memory_events_before']=before
                report['memory_events_after']=after
                if int(after.get('oom_kill',0))>int(before.get('oom_kill',0)):
                    report['stop_reason']=report['stop_reason'] or 'KERNEL_MEMORY_LIMIT'
                report['cgroup_CPU_seconds']=None if initial_cpu is None else self.cpu_seconds()-initial_cpu
            except BaseException as caught:
                report['cleanup_errors'].append('final telemetry/empty: '+repr(caught))
            try:
                os.write(self.pipe_write,b'IDLE\n')
            except OSError as caught:
                report['cleanup_errors'].append('watchdog idle: '+repr(caught))
            wrss,wmem=struct.unpack('QQ',self.peaks[:])
            elapsed=time.monotonic()-start
            report.update(wall_seconds=elapsed,peak_aggregate_RSS_bytes_sampled=max(peak_rss,wrss),
                peak_cgroup_memory_current_bytes_sampled=max(peak_memory,wmem),workspace_bytes_max_sampled=peak_disk,
                sample_interval_seconds=self.sample_interval,cgroup_settings=self.settings,
                RSS_safety_guard_bytes=self.rss_guard,disk_safety_guard_bytes=disk_guard,
                logical_CPUs=os.cpu_count(),observed_peaks_are_not_continuous_absolute_bounds=True)
            cpu=report.get('cgroup_CPU_seconds')
            report['average_total_machine_CPU_percent']=None if cpu is None else 100*cpu/(elapsed*os.cpu_count())
            if report['cleanup_errors']:
                report['status']='CLEANUP_FAILED'
            elif error is not None:
                report['status']='MONITOR_ERROR' if process is not None else 'START_ERROR'
            elif report['stop_reason']:
                report['status']='STOPPED_LIMIT' if report['stop_reason'] in ('WALL_TIME_LIMIT','RSS_SAFETY_GUARD','DISK_SAFETY_GUARD','KERNEL_MEMORY_LIMIT') else 'STOPPED_SAFETY'
            else:
                report['status']='PASS' if report['exit_code']==0 else 'EXIT_NONZERO'
            _atomic_json(artifacts/'report.json',report)
            self.events.append(report)
        if error is not None or report['cleanup_errors']:
            raise StageFailure(report) from error
        return report

    def close(self):
        if self._closed:
            return self.close_report
        report={'owned_group':str(self.group),'errors':[],'group_empty':False,'group_removed':False}
        try:
            if self.populated():
                self.kill()
            report['group_empty']=self._empty(self.cleanup_timeout)
            require(report['group_empty'],'Cleanup timeout: cgroup still populated')
        except BaseException as error:
            report['errors'].append('empty: '+repr(error))
        try:
            if report['group_empty']:
                os.write(self.pipe_write,b'DONE\n')
            # If empty could not be established, EOF tells the independent
            # watchdog to perform its own bounded kill/empty/remove attempt.
        except OSError:
            pass
        os.close(self.pipe_write)
        end=time.monotonic()+self.cleanup_timeout
        while True:
            pid,status=os.waitpid(self.watchdog,os.WNOHANG)
            if pid:
                report['watchdog_wait_status']=status
                break
            if time.monotonic()>=end:
                os.kill(self.watchdog,signal.SIGKILL)
                report['errors'].append('watchdog failed to exit before timeout')
                reap_end=time.monotonic()+self.cleanup_timeout
                while time.monotonic()<reap_end:
                    found,status=os.waitpid(self.watchdog,os.WNOHANG)
                    if found:
                        report['watchdog_wait_status']=status
                        break
                    time.sleep(.02)
                else:
                    report['watchdog_wait_status']=None
                    report['errors'].append('watchdog exit status UNKNOWN after bounded reap')
                break
            time.sleep(.02)
        os.close(self.event_read)
        self.peaks.close()
        try:
            require(all((DELEGATED_ROOT/n).read_text()==v for n,v in self.initial_parent_limits.items()),'Parent cgroup configuration changed')
            if report['group_empty']:
                self._remove(self.cleanup_timeout)
                report['group_removed']=True
        except BaseException as error:
            report['errors'].append('remove/parent verification: '+repr(error))
        os.close(self._cgfd)
        self._cgfd=None
        self._closed=True
        self.close_report=report
        target=self.root/'EVIDENCE/guardian'/('close_'+self.group.name+'.json')
        target.parent.mkdir(parents=True,exist_ok=True)
        _atomic_json(target,report)
        require(not report['errors'],'Guardian cleanup failed: '+repr(report))
        return report

    def __enter__(self):
        return self

    def __exit__(self,kind,value,tb):
        try:
            self.close()
        except BaseException:
            if kind is None:
                raise
        return False
