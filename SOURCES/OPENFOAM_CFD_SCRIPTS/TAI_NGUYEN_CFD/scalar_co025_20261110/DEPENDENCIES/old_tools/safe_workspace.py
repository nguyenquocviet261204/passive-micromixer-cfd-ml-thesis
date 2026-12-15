"""Fail-closed, descriptor-anchored logical byte accounting, Linux only.

Regular files count once per (device,inode). A symlink counts only its own
lstat size, never its target again. Directory metadata is excluded. Links are
validated component by component but directory links are never traversed.
This is sampled accounting, not an atomic filesystem snapshot or a security
sandbox against another same-UID process intentionally rewriting the tree.
"""
import os
import stat
from collections import deque
from pathlib import Path


class UnsafeWorkspace(RuntimeError):
    pass


def _need(ok, text):
    if not ok:
        raise UnsafeWorkspace(text)


def _directory(root_fd, components):
    fd = os.dup(root_fd)
    try:
        for name in components:
            following = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = following
        return fd
    except BaseException:
        os.close(fd)
        raise


def _validate_link(root_fd, root, relative):
    pending = deque(relative)
    resolved = []
    hops = 0
    seen = set()
    while pending:
        name = pending.popleft()
        if name in ('', '.'):
            continue
        if name == '..':
            _need(bool(resolved), 'Symlink escapes workspace')
            resolved.pop()
            continue
        parent = _directory(root_fd, resolved)
        try:
            before = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if stat.S_ISLNK(before.st_mode):
                state = (tuple(resolved), name, tuple(pending))
                _need(state not in seen and hops < 40, 'Symlink cycle or excessive chain')
                seen.add(state)
                hops += 1
                target = os.readlink(name, dir_fd=parent)
                after = os.stat(name, dir_fd=parent, follow_symlinks=False)
                _need((before.st_ino,before.st_dev,before.st_mtime_ns,before.st_size) ==
                      (after.st_ino,after.st_dev,after.st_mtime_ns,after.st_size), 'Symlink changed during verification')
                if os.path.isabs(target):
                    # Reject an external hop even if a later link could return.
                    parts = Path(target).parts
                    prefix = root.parts
                    _need(parts[:len(prefix)] == prefix, 'Absolute symlink escapes workspace')
                    resolved = []
                    parts = parts[len(prefix):]
                else:
                    parts = target.split('/')
                pending.extendleft(reversed(parts))
            else:
                _need(stat.S_ISDIR(before.st_mode) or stat.S_ISREG(before.st_mode), 'Unsupported link target')
                if pending:
                    _need(stat.S_ISDIR(before.st_mode), 'Non-directory in link path')
                resolved.append(name)
        finally:
            os.close(parent)


def disk_bytes(root):
    root = Path(os.path.abspath(root))
    root_fd = None
    try:
        _need(root.resolve(strict=True) == root, 'Workspace root or ancestor is a symlink')
        info = root.lstat()
        _need(stat.S_ISDIR(info.st_mode), 'Workspace is not a directory')
        root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        seen = set()
        total = 0

        def visit(fd, relative):
            nonlocal total
            for name in sorted(os.listdir(fd)):
                try:
                    item = os.stat(name, dir_fd=fd, follow_symlinks=False)
                except FileNotFoundError:
                    # OpenFOAM purgeWrite may remove an entry after listdir.
                    # No link was observed/followed; absent bytes cannot add usage.
                    # Errors while validating an observed symlink remain fatal.
                    continue
                path = relative + [name]
                identity = (item.st_dev, item.st_ino)
                if stat.S_ISLNK(item.st_mode):
                    _validate_link(root_fd, root, path)
                    check = os.stat(name, dir_fd=fd, follow_symlinks=False)
                    _need((item.st_ino,item.st_dev,item.st_mtime_ns,item.st_size) ==
                          (check.st_ino,check.st_dev,check.st_mtime_ns,check.st_size), 'Link changed while counting')
                    total += item.st_size
                elif stat.S_ISREG(item.st_mode):
                    if identity not in seen:
                        seen.add(identity)
                        total += item.st_size
                elif stat.S_ISDIR(item.st_mode):
                    try:
                        child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                    except FileNotFoundError:
                        # Directory vanished between lstat and O_NOFOLLOW open.
                        # Replacement/ELOOP/permission errors are NOT suppressed.
                        continue
                    try:
                        opened = os.fstat(child)
                        _need((opened.st_dev,opened.st_ino) == identity, 'Directory replaced during scan')
                        visit(child, path)
                    finally:
                        os.close(child)
                else:
                    raise UnsafeWorkspace('Unsupported filesystem object: ' + '/'.join(path))
        visit(root_fd, [])
        return total
    except (OSError, RuntimeError) as error:
        if isinstance(error, UnsafeWorkspace):
            raise
        raise UnsafeWorkspace('Cannot safely verify workspace: ' + str(error)) from error
    finally:
        if root_fd is not None:
            os.close(root_fd)
