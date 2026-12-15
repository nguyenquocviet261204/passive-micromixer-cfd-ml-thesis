"""Scalar/MI definitions v1. No solver, no clipping, no synthetic fallback."""
import math
import numpy as np

VERSION='SCALAR_MI_PROTOCOL_V1'

def vector(values,name):
    array=np.asarray(values,dtype=float)
    if array.ndim!=1 or not len(array) or not np.isfinite(array).all():
        raise ValueError('Invalid finite vector: '+name)
    return array

def mixing_index(concentration,weights,*,weight_kind,reference_mean=.5,bound_tolerance=1e-6,mean_tolerance=5e-4):
    c=vector(concentration,'C');w=vector(weights,'weights')
    if c.shape!=w.shape or (w<0).any() or w.sum()<=0:raise ValueError('Invalid weights; reverse flow must not be hidden')
    if weight_kind not in ('AREA','FORWARD_VOLUME_FLUX'):raise ValueError('Unknown weighting convention')
    if not 0<reference_mean<1:raise ValueError('Degenerate unmixed reference')
    if not math.isfinite(float(w.sum())):raise ValueError('Nonfinite total weight')
    w=w/w.sum()
    mean=float(np.dot(w,c))
    variance=float(np.dot(w,(c-mean)**2))
    if not math.isfinite(mean) or not math.isfinite(variance):raise ValueError('Nonfinite moments')
    reference_variance=reference_mean*(1-reference_mean)
    raw=1-math.sqrt(variance/reference_variance)
    checks={'bounds':bool(c.min()>=-bound_tolerance and c.max()<=1+bound_tolerance),
            'mean':abs(mean-reference_mean)<=mean_tolerance}
    return {'definition_version':VERSION,'weight_kind':weight_kind,'MI_raw_fraction':raw,'MI_raw_percent':100*raw,
        'weighted_mean':mean,'weighted_variance':variance,'unmixed_reference_variance':reference_variance,
        'C_min':float(c.min()),'C_max':float(c.max()),'outside_0_1_count':int(((c<0)|(c>1)).sum()),
        'checks':checks,'status':'PASS' if all(checks.values()) else 'FAIL','clipped':False}

def scalar_balance(convective_outward,diffusive_outward,inlet_advective_scalar_scale):
    a=vector(convective_outward,'advective scalar flux');d=vector(diffusive_outward,'diffusive scalar flux')
    if a.shape!=d.shape or not math.isfinite(inlet_advective_scalar_scale) or inlet_advective_scalar_scale<=0:
        raise ValueError('Invalid balance inputs')
    signed=float((a+d).sum())
    relative=abs(signed)/inlet_advective_scalar_scale
    return {'net_outward_scalar_flux_m3_s':signed,'relative_balance_error':relative,
            'status':'PASS' if relative<=1e-6 else 'FAIL','includes_diffusive_boundary_flux':True}

def history_gate(times,mi_values,initial_C_residuals,latest_field_time):
    t=vector(times,'iterations');mi=vector(mi_values,'MI history');r=vector(initial_C_residuals,'C initial residuals')
    if not (t.shape==mi.shape==r.shape) or (r<0).any():raise ValueError('History shape or residual invalid')
    if len(set(t.tolist()))!=len(t) or (np.diff(t)<=0).any():raise ValueError('Distinct increasing iterations required')
    checks={'five_distinct_saved_samples':len(t)>=5,'residuals':bool((r[-5:]<=1e-8).all()),
            'MI_stability':float(np.ptp(mi[-5:]))<=.001,'time_matches_fields':float(t[-1])==latest_field_time}
    return {'checks':checks,'status':'PASS' if all(checks.values()) else 'FAIL'}

def numerical_diffusion_gate(*,mi_zero_D,mi_physical,mi_fine_upwind,mi_medium):
    values=[mi_zero_D,mi_physical,mi_fine_upwind,mi_medium]
    if any(v is None or not math.isfinite(v) for v in values):raise ValueError('All measured controls required; no fallback')
    checks={'D0_absolute_MI':abs(mi_zero_D)<=.005,'D0_relative_to_physical':mi_physical>0 and abs(mi_zero_D)<=.1*mi_physical,
            'scheme_sensitivity':abs(mi_fine_upwind-mi_physical)<=.005,'medium_fine_MI_change':abs(mi_medium-mi_physical)<=.005}
    return {'checks':checks,'status':'PASS' if all(checks.values()) else 'FAIL',
            'not_general_advection_validation':True}
