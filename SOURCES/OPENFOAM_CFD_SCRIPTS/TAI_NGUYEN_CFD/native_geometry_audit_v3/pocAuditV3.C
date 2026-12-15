// v3: independent topology plus non-overlapping capture zones; read-only OpenFOAM 14.
#include "argList.H"
#include "Time.H"
#include "fvMesh.H"
#include "polyBoundaryMesh.H"
#include "polyPatch.H"
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <map>
#include <set>
#include <string>
#include <stdexcept>
#include <vector>

struct BaffleSpec
{
    double x_center, h, t;
    std::string wall_attachment;
    std::vector<std::pair<double,double>> profile; // x and depth from attachment, mm
};

// Margin and tolerance are in mm. Both capture and verification use these.
static constexpr double CAPTURE_MARGIN_MM = 1e-4;
static constexpr double CAPTURE_TOL_MM = 1e-6;

static bool closeMM(double observed, double expected)
{
    return std::abs(observed-expected) <= 1e-6;
}

bool verifyGeometry(int N, double S, double h, double t,
                    const std::string& shape, std::vector<BaffleSpec> observed)
{
    if (observed.size() != static_cast<std::size_t>(N))
    {
        std::cout << "FAIL_BAFFLE_COUNT expected=" << N
                  << " observed=" << observed.size() << '\n';
        return false;
    }
    std::sort(observed.begin(), observed.end(),
        [](const BaffleSpec& a, const BaffleSpec& b){ return a.x_center < b.x_center; });
    bool all = true;
    for (int i=0; i<N; ++i)
    {
        const BaffleSpec& b=observed[i];
        const double expectedX=15.5+i*S;
        const std::string expectedWall=(i%2==0 ? "BOTTOM" : "TOP");
        const bool xOK=closeMM(b.x_center,expectedX);
        const bool hOK=closeMM(b.h,h), tOK=closeMM(b.t,t);
        const bool wallOK=b.wall_attachment==expectedWall;
        const bool captureOK=std::abs(b.x_center-expectedX)+b.t/2 <= S/2-CAPTURE_MARGIN_MM+CAPTURE_TOL_MM;
        bool profileOK=true;
        for (const auto& q:b.profile)
        {
            const double u=std::min(1.0, std::abs(q.first-b.x_center)/(b.t/2));
            double expectedDepth=0;
            if (shape=="TRAP") expectedDepth=(u<=0.25 ? b.h : b.h*(1-u)/0.75);
            else if (shape=="TRI") expectedDepth=b.h*(1-u);
            else if (shape=="ROUND") expectedDepth=b.h*(1-3*u*u+2*u*u*u);
            // RECT has vertical sides with any depth at u=1.
            else if (shape=="RECT") expectedDepth=(u>=1-1e-9 ? q.second : b.h);
            else profileOK=false;
            if (!closeMM(q.second,expectedDepth)) profileOK=false;
        }
        const bool pass=xOK && hOK && tOK && wallOK && captureOK && profileOK;
        all=all && pass;
        std::cout << "Audit Baffle " << i+1 << " (" << b.wall_attachment
                  << "): " << (pass ? "PASS" : "FAIL")
                  << " | x=" << b.x_center << " h=" << b.h << " t=" << b.t << '\n';
        if (!xOK) std::cout << "  FAIL x_center_mm delta=" << b.x_center-expectedX << '\n';
        if (!hOK) std::cout << "  FAIL h_mm expected=" << h << " delta=" << b.h-h << '\n';
        if (!tOK) std::cout << "  FAIL t_mm delta=" << b.t-t << '\n';
        if (!wallOK) std::cout << "  FAIL wall_attachment expected=" << expectedWall << '\n';
        if (!captureOK) std::cout << "  FAIL_CAPTURE_ZONE\n";
        if (!profileOK) std::cout << "  FAIL_PROFILE " << shape << '\n';
    }
    return all;
}

class Components
{
    std::vector<int> parent;
public:
    explicit Components(std::size_t n):parent(n) { for (std::size_t i=0;i<n;++i) parent[i]=i; }
    int root(int i) { while (parent[i]!=i) { parent[i]=parent[parent[i]]; i=parent[i]; } return i; }
    void join(int a,int b) { a=root(a); b=root(b); if(a!=b) parent[b]=a; }
};

int main(int argc,char* argv[])
{
    Foam::argList::noParallel();
    Foam::argList::validArgs.append("N_baffles");
    Foam::argList::validArgs.append("S_mm");
    Foam::argList::validArgs.append("h_mm");
    Foam::argList::validArgs.append("t_mm");
    Foam::argList::validArgs.append("shape");
    using namespace Foam;
    #include "setRootCase.H"
    int N=0; double S=0,h=0,t=0;
    try
    {
        std::size_t used;
        const std::string ns=args[1].c_str(); N=std::stoi(ns,&used);
        if (used!=ns.size()) throw std::invalid_argument("N");
        double* values[]={&S,&h,&t};
        for(int i=0;i<3;++i)
        {
            const std::string s=args[i+2].c_str();
            *values[i]=std::stod(s,&used);
            if(used!=s.size() || !std::isfinite(*values[i]) || *values[i]<=0)
                throw std::invalid_argument("dimension");
        }
    }
    catch(const std::exception& e) { std::cerr<<"FAIL_ARGUMENTS "<<e.what()<<'\n'; return 2; }
    const std::string shape=args[5].c_str();
    if(N<2 || N>8 || t>=S || (shape!="TRAP" && shape!="TRI" && shape!="RECT" && shape!="ROUND"))
    { std::cerr<<"FAIL_ARGUMENTS range or shape\n"; return 2; }
    Time runTime(Time::controlDictName,args,false);
    #include "createMesh.H"
    label patchI=-1;
    forAll(mesh.poly().boundary(), i)
        if(mesh.poly().boundary()[i].name()=="walls") patchI=i;
    if(patchI<0) { std::cerr<<"FAIL_MISSING_WALLS\n"; return 2; }
    const polyPatch& patch=mesh.poly().boundary()[patchI];
    const pointField& localPoints=patch.localPoints();
    double ymin=GREAT,ymax=-GREAT,zmin=GREAT,zmax=-GREAT;
    for(const point& p:localPoints)
    { ymin=std::min(ymin,double(p.y())); ymax=std::max(ymax,double(p.y()));
      zmin=std::min(zmin,double(p.z())); zmax=std::max(zmax,double(p.z())); }
    const double tol=1e-12; // 1e-9 mm, used only for axis-plane classification
    std::vector<label> obstacleFaces;
    forAll(patch,j)
    {
        const face& f=mesh.faces()[patch.start()+j];
        double yl=GREAT,yh=-GREAT,zl=GREAT,zh=-GREAT;
        for(label k:f)
        { const point& p=mesh.points()[k]; yl=std::min(yl,double(p.y())); yh=std::max(yh,double(p.y()));
          zl=std::min(zl,double(p.z())); zh=std::max(zh,double(p.z())); }
        // Remove front/back and flat channel walls by whole face, retaining baffle roots.
        if(zh-zl<=tol || (std::abs(yl-ymin)<=tol && std::abs(yh-ymin)<=tol)
                        || (std::abs(yl-ymax)<=tol && std::abs(yh-ymax)<=tol)) continue;
        obstacleFaces.push_back(patch.start()+j);
    }
    Components connected(obstacleFaces.size());
    std::map<label,int> vertexOwner;
    for(std::size_t i=0;i<obstacleFaces.size();++i)
        for(label vertex:mesh.faces()[obstacleFaces[i]])
        {
            const auto added=vertexOwner.insert({vertex,static_cast<int>(i)});
            if(!added.second) connected.join(i,added.first->second);
        }
    std::map<int,std::set<label>> groups;
    for(std::size_t i=0;i<obstacleFaces.size();++i)
        for(label vertex:mesh.faces()[obstacleFaces[i]]) groups[connected.root(i)].insert(vertex);
    std::vector<BaffleSpec> observed;
    std::cout<<std::fixed<<std::setprecision(6)
             <<"GEOMETRY_READ_ONLY patch=walls local_points="<<localPoints.size()
             <<" side_faces="<<obstacleFaces.size()<<" independent_baffles="<<groups.size()
             <<" channel_y_mm="<<(ymax-ymin)*1000<<" channel_z_mm="<<(zmax-zmin)*1000<<'\n';
    for(const auto& group:groups)
    {
        double xl=GREAT,xr=-GREAT,yl=GREAT,yh=-GREAT;
        for(label k:group.second)
        { const point& p=mesh.points()[k]; xl=std::min(xl,double(p.x())); xr=std::max(xr,double(p.x()));
          yl=std::min(yl,double(p.y())); yh=std::max(yh,double(p.y())); }
        const bool bottom=std::abs(yl-ymin)<=tol, top=std::abs(yh-ymax)<=tol;
        if(bottom==top) { std::cerr<<"FAIL_ATTACHMENT ambiguous or detached wall\n"; return 1; }
        BaffleSpec b;
        b.x_center=(xl+xr)*500; b.h=(yh-yl)*1000; b.t=(xr-xl)*1000;
        b.wall_attachment=bottom?"BOTTOM":"TOP";
        for(label k:group.second)
        { const point& p=mesh.points()[k]; b.profile.push_back({p.x()*1000,(bottom?p.y()-ymin:ymax-p.y())*1000}); }
        observed.push_back(b);
    }
    // Count physical components independently before any N-dependent capture.
    // This prevents an N-zone loop from manufacturing an N-baffle count.
    if(observed.size()!=static_cast<std::size_t>(N))
    {
        verifyGeometry(N,S,h,t,shape,observed);
        std::cout<<"GEOMETRY_AUDIT FAIL NO_MESH_WRITE\n";
        return 1;
    }
    std::vector<BaffleSpec> captured;
    std::set<std::size_t> used;
    for(int i=0;i<N;++i)
    {
        const double expected=15.5+i*S, left=expected-S/2+CAPTURE_MARGIN_MM, right=expected+S/2-CAPTURE_MARGIN_MM;
        std::vector<std::size_t> candidates;
        for(std::size_t j=0;j<observed.size();++j)
            if(observed[j].x_center>=left && observed[j].x_center<=right)
                candidates.push_back(j);
        if(candidates.size()!=1 || used.count(candidates.front()))
        {
            std::cout<<"FAIL_CAPTURE_ZONE index="<<i+1<<" candidates="<<candidates.size()<<'\n';
            return 1;
        }
        const std::size_t j=candidates.front();
        const BaffleSpec& component=observed[j];
        if(component.x_center-component.t/2 < left-1e-6
          || component.x_center+component.t/2 > right+1e-6)
        {
            std::cout<<"FAIL_CAPTURE_ZONE truncated component index="<<i+1<<'\n';
            return 1;
        }
        // The flat channel faces were excluded above. Keep all profile points,
        // including y=wall attachment, so the base width and full height survive.
        double xl=GREAT,xr=-GREAT,depthMin=GREAT,depthMax=-GREAT;
        for(const auto& p:component.profile)
            if(p.first>=left-1e-6 && p.first<=right+1e-6)
            {
                xl=std::min(xl,p.first); xr=std::max(xr,p.first);
                depthMin=std::min(depthMin,p.second);
                depthMax=std::max(depthMax,p.second);
            }
        if(xl==GREAT || !closeMM(depthMin,0))
        {
            std::cout<<"NOT_VERIFIED_CAPTURE_ROOT index="<<i+1<<'\n';
            return 2;
        }
        BaffleSpec b=component;
        b.x_center=(xl+xr)/2; b.t=xr-xl; b.h=depthMax-depthMin;
        captured.push_back(b); used.insert(j);
        std::cout<<"SPATIAL_CAPTURE "<<i+1<<" x_min_mm="<<left
                 <<" x_max_mm="<<right<<" points="<<b.profile.size()<<'\n';
    }
    const bool pass=verifyGeometry(N,S,h,t,shape,captured);
    std::cout<<"GEOMETRY_AUDIT "<<(pass?"PASS":"FAIL")<<" tolerance_mm=0.000001 NO_MESH_WRITE\n";
    return pass?0:1;
}
