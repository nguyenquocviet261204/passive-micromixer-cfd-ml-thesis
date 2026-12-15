// Frozen-field measurement only: no solve(), relax(), constrain(), time loop or write().
#include "argList.H"
#include "Time.H"
#include "fvMesh.H"
#include "volFields.H"
#include "surfaceFields.H"
#include "fvMatrices.H"
#include "fvSchemes.H"
#include "fvmDdt.H"
#include "fvmDiv.H"
#include "fvmLaplacian.H"
#include "fvcFlux.H"
#include "fvcSnGrad.H"
#include "fvcSurfaceIntegrate.H"
#include <iostream>
#include <iomanip>
#include <set>
#include <vector>
#include <cmath>

using namespace Foam;

int main(int argc,char* argv[])
{
    argList::addOption("fieldTime","time","Exact retained final field, no integration");
    #include "setRootCase.H"
    Time runTime(Time::controlDictName,args,false); // Function objects disabled.
    #include "createMesh.H"
    const word ft(args.optionLookupOrDefault<word>("fieldTime","496"));
    volScalarField C(IOobject("C",ft,mesh,IOobject::MUST_READ,IOobject::NO_WRITE),mesh);
    surfaceScalarField phi(IOobject("phi",ft,mesh,IOobject::MUST_READ,IOobject::NO_WRITE),mesh);
    if(C.dimensions()!=dimless||phi.dimensions()!=dimVolume/dimTime)
        FatalErrorInFunction<<"Incorrect frozen field units"<<exit(FatalError);
    const scalarField unchangedC(C.primitiveField());
    C.correctBoundaryConditions(); // Evaluate patch definitions; internal C is untouched.
    volScalarField D(IOobject("DC",ft,mesh,IOobject::NO_READ,IOobject::NO_WRITE),
        mesh,dimensionedScalar("D",dimKinematicViscosity,1e-9));
    mesh.schemes().setFluxRequired(C.name()); // Retain assembly flux, no coefficient change.
    fvScalarMatrix conv(fvm::div(phi,C,"div(phi,C)"));
    fvScalarMatrix lap(fvm::laplacian(D,C,"laplacian(DC,C)"));
    fvScalarMatrix equation(fvm::ddt(C)+conv-lap); // Original steady, UNRELAXED operator.
    const surfaceScalarField adv(fvc::flux(phi,C,"div(phi,C)"));
    const surfaceScalarField diff(-lap.flux());
    const surfaceScalarField physical(adv+diff),matrixFlux(equation.flux());
    const dimensionedScalar constantD("D",dimKinematicViscosity,1e-9);
    const surfaceScalarField diffSnGrad(-constantD*fvc::snGrad(C)*mesh.magSf());
    const scalarField phiNet(fvc::surfaceIntegrate(phi)().primitiveField()*mesh.V());
    const scalarField net(fvc::surfaceIntegrate(physical)().primitiveField()*mesh.V());
    const scalarField boundedTerm(-C.primitiveField()*phiNet);
    const scalarField targetResidual(net+boundedTerm);
    const scalarField nativeResidual(equation.residual());
    scalarField AxMinusB(equation.diag()*C.primitiveField()-equation.source());
    forAll(mesh.neighbour(),f)
    {
        const label o=mesh.owner()[f],n=mesh.neighbour()[f];
        AxMinusB[o]+=equation.upper()[f]*C[n];
        AxMinusB[n]+=equation.lower()[f]*C[o];
    }
    forAll(mesh.boundary(),p)
    {
        if(C.boundaryField()[p].coupled())
            FatalErrorInFunction<<"This PoC requires the stored reconstructed serial mesh"<<exit(FatalError);
        forAll(mesh.boundary()[p].faceCells(),j)
        {
            const label cell=mesh.boundary()[p].faceCells()[j];
            AxMinusB[cell]+=equation.internalCoeffs()[p][j]*C[cell]-equation.boundaryCoeffs()[p][j];
        }
    }
    scalar tracerIn=0,volumeIn=0,boundaryNet=0,advNet=0,diffNet=0;
    scalar fluxIdentity=gMax(mag(matrixFlux.primitiveField()-physical.primitiveField()));
    scalar diffIdentity=gMax(mag(diff.primitiveField()-diffSnGrad.primitiveField()));
    std::cout<<std::setprecision(17)<<"POC_AUDIT {\"field_time\":\""<<ft
        <<"\",\"cells\":"<<C.size()<<",\"patches\":[";
    forAll(mesh.boundary(),p)
    {
        if(p)std::cout<<",";
        const scalar ja=gSum(adv.boundaryField()[p]),jd=gSum(diff.boundaryField()[p]);
        const scalar jp=gSum(phi.boundaryField()[p]);
        advNet+=ja;diffNet+=jd;boundaryNet+=ja+jd;
        if(mesh.boundary()[p].name()=="inletA"||mesh.boundary()[p].name()=="inletB")
        {
            forAll(phi.boundaryField()[p],j)
            {
                const scalar q=phi.boundaryField()[p][j];
                if(q<0){volumeIn-=q;tracerIn-=adv.boundaryField()[p][j];}
            }
        }
        fluxIdentity=max(fluxIdentity,gMax(mag(matrixFlux.boundaryField()[p]-physical.boundaryField()[p])));
        diffIdentity=max(diffIdentity,gMax(mag(diff.boundaryField()[p]-diffSnGrad.boundaryField()[p])));
        std::cout<<"{\"name\":\""<<mesh.boundary()[p].name()<<"\",\"faces\":"
            <<mesh.boundary()[p].size()<<",\"volume_flux_m3_s\":"<<jp
            <<",\"advective_m3_s\":"<<ja<<",\"diffusive_outward_m3_s\":"<<jd<<"}";
    }
    if(tracerIn<=0||volumeIn<=0)FatalErrorInFunction<<"Invalid tracer normalization"<<exit(FatalError);
    std::cout<<"],\"tracer_in_advective_m3_s\":"<<tracerIn
        <<",\"volume_in_m3_s\":"<<volumeIn
        <<",\"advective_boundary_net_m3_s\":"<<advNet
        <<",\"diffusive_boundary_net_m3_s\":"<<diffNet
        <<",\"physical_boundary_net_m3_s\":"<<boundaryNet
        <<",\"physical_balance_relative\":"<<mag(boundaryNet)/tracerIn
        <<",\"bounded_term_signed_m3_s\":"<<gSum(boundedTerm)
        <<",\"bounded_term_L1_over_tracer_in\":"<<gSum(mag(boundedTerm))/tracerIn
        <<",\"bounded_source_contribution_signed_over_tracer_in\":"<<-gSum(boundedTerm)/tracerIn
        <<",\"physical_cell_net_L1_over_tracer_in\":"<<gSum(mag(net))/tracerIn
        <<",\"Ax_minus_b_L1_m3_s\":"<<gSum(mag(AxMinusB))
        <<",\"Ax_minus_b_L2_m3_s\":"<<Foam::sqrt(gSum(sqr(AxMinusB)))
        <<",\"Ax_minus_b_Linf_m3_s\":"<<gMax(mag(AxMinusB))
        <<",\"Ax_minus_b_L1_over_tracer_in\":"<<gSum(mag(AxMinusB))/tracerIn
        <<",\"Ax_minus_b_signed_sum_over_tracer_in\":"<<gSum(AxMinusB)/tracerIn
        <<",\"assembly_vs_flux_plus_bounded_Linf_m3_s\":"<<gMax(mag(AxMinusB-targetResidual))
        <<",\"native_residual_plus_Ax_minus_b_Linf_m3_s\":"<<gMax(mag(nativeResidual+AxMinusB))
        <<",\"matrix_flux_vs_physical_flux_Linf_m3_s\":"<<fluxIdentity
        <<",\"diffusive_flux_vs_snGrad_Linf_m3_s\":"<<diffIdentity
        <<",\"global_surface_theorem_error_m3_s\":"<<mag(gSum(net)-boundaryNet)
        <<",\"internal_C_change_Linf\":"<<gMax(mag(C.primitiveField()-unchangedC))
        <<",\"Cmin\":"<<gMin(C.primitiveField())<<",\"Cmax\":"<<gMax(C.primitiveField());

    // Reconstruct the TWO actual obstacle profiles from polyMesh boundary faces.
    // Side faces extruded in z are retained; outer channel walls and z planes are removed.
    std::set<std::pair<scalar,scalar>> profiles[2];label sideFaces[2]={0,0};
    scalar zmin=GREAT,zmax=-GREAT,ymin=GREAT,ymax=-GREAT;
    for(const point& pt:mesh.points()){zmin=min(zmin,pt.z());zmax=max(zmax,pt.z());ymin=min(ymin,pt.y());ymax=max(ymax,pt.y());}
    const scalar tol=1e-12,mid=(ymin+ymax)/2;
    forAll(mesh.boundary(),p)
    {
        if(mesh.boundary()[p].name()!="walls")continue;
        forAll(mesh.boundary()[p],j)
        {
            const face& f=mesh.faces()[mesh.boundary()[p].start()+j];
            scalar zl=GREAT,zh=-GREAT,yl=GREAT,yh=-GREAT;
            for(label k:f){const point& pt=mesh.points()[k];zl=min(zl,pt.z());zh=max(zh,pt.z());yl=min(yl,pt.y());yh=max(yh,pt.y());}
            if(zh-zl<=tol || (mag(yl-ymin)<=tol&&mag(yh-ymin)<=tol)
                ||(mag(yl-ymax)<=tol&&mag(yh-ymax)<=tol))continue;
            const int side=yh<mid?0:(yl>mid?1:-1);
            if(side<0)FatalErrorInFunction<<"Unexpected interior wall crossing centerline"<<exit(FatalError);
            sideFaces[side]++;
            for(label k:f){const point& pt=mesh.points()[k];profiles[side].insert({pt.x(),side==0?pt.y()-ymin:ymax-pt.y()});}
        }
    }
    std::cout<<",\"geometry\":{\"channel_width_m\":"<<ymax-ymin
        <<",\"channel_depth_m\":"<<zmax-zmin<<",\"baffles\":[";
    scalar centers[2];
    for(int side=0;side<2;side++)
    {
        if(side)std::cout<<",";
        if(profiles[side].size()<4)FatalErrorInFunction<<"Obstacle points missing"<<exit(FatalError);
        scalar xl=GREAT,xr=-GREAT,h=0,tipL=GREAT,tipR=-GREAT;
        for(auto q:profiles[side]){xl=min(xl,q.first);xr=max(xr,q.first);h=max(h,q.second);}
        for(auto q:profiles[side])if(mag(q.second-h)<=tol){tipL=min(tipL,q.first);tipR=max(tipR,q.first);}
        centers[side]=(xl+xr)/2;
        std::cout<<"{\"attachment\":\""<<(side==0?"BOTTOM":"TOP")<<"\",\"side_faces\":"<<sideFaces[side]
            <<",\"unique_profile_points\":"<<profiles[side].size()<<",\"x_left_m\":"<<xl
            <<",\"x_right_m\":"<<xr<<",\"center_x_m\":"<<centers[side]<<",\"h_m\":"<<h
            <<",\"t_m\":"<<xr-xl<<",\"tip_width_m\":"<<tipR-tipL
            <<",\"left_ramp_angle_deg\":"<<std::atan2(h,tipL-xl)*180/std::acos(-1.0)
            <<",\"right_ramp_angle_deg\":"<<std::atan2(h,xr-tipR)*180/std::acos(-1.0)
            <<",\"profile_xy_depth_m\":[";
        bool first=true;for(auto q:profiles[side]){if(!first)std::cout<<",";first=false;std::cout<<"["<<q.first<<","<<q.second<<"]";}
        std::cout<<"]}";
    }
    std::cout<<"],\"S_m\":"<<centers[1]-centers[0]<<"}}"<<std::endl;
    Info<<"POC_AUDIT_COMPLETE NO_SOLVE NO_RELAX NO_CFD_WRITE"<<endl;
    return 0;
}
