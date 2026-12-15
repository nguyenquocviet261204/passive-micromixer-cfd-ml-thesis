"""Geometry preflight only; no blockMesh, CFD, optimization or training.

The margins are explicit design inputs, not established CFD validation gates.
The original generator's STAGGERED placement and geometry restrictions apply.
"""
from dataclasses import dataclass
import json
import math
import unittest

L_MM=50.0
FIRST_CENTER_MM=15.5
LEGACY_H_MAX_MM=0.4875
LEGACY_MIN_LONGITUDINAL_GAP_MM=0.025
SHAPES=('RECT','TRAP','ROUND','TRI')


@dataclass(frozen=True)
class Design:
    shape:str
    N_baffles:int
    Re:float
    h_mm:float
    t_mm:float
    S_mm:float


def check(d, inlet_margin_mm, outlet_margin_mm):
    errors=[]
    if d.shape not in SHAPES: errors.append('unknown_shape')
    if type(d.N_baffles) is not int or not 2<=d.N_baffles<=8: errors.append('N_must_be_integer_2_to_8')
    for name in ('Re','h_mm','t_mm','S_mm'):
        value=getattr(d,name)
        if not isinstance(value,(int,float)) or isinstance(value,bool) or not math.isfinite(value) or value<=0:
            errors.append(name+'_must_be_finite_positive')
    for name,val in (('inlet_margin_mm',inlet_margin_mm),('outlet_margin_mm',outlet_margin_mm)):
        if not isinstance(val,(int,float)) or isinstance(val,bool) or not math.isfinite(val) or val<=0: errors.append(name+'_must_be_finite_positive')
    if errors: return {'valid':False,'errors':errors}
    if d.h_mm>LEGACY_H_MAX_MM: errors.append('height_above_legacy_generator_limit')
    if d.t_mm>=d.S_mm: errors.append('baffles_touch_or_overlap')
    if d.S_mm-d.t_mm<LEGACY_MIN_LONGITUDINAL_GAP_MM: errors.append('longitudinal_gap_below_legacy_0.025_mm')
    positions=[FIRST_CENTER_MM+i*d.S_mm for i in range(d.N_baffles)]
    inlet_actual=positions[0]-d.t_mm/2
    outlet_actual=L_MM-(positions[-1]+d.t_mm/2)
    span=(d.N_baffles-1)*d.S_mm+d.t_mm
    effective=L_MM-inlet_margin_mm-outlet_margin_mm
    if inlet_actual<inlet_margin_mm: errors.append('insufficient_inlet_margin')
    if outlet_actual<outlet_margin_mm: errors.append('insufficient_outlet_margin')
    if span>effective: errors.append('span_exceeds_effective_length')
    return {'valid':not errors,'errors':errors,'walls':[{'index':i+1,'center_mm':x,'attachment':'BOTTOM' if i%2==0 else 'TOP'} for i,x in enumerate(positions)],
            'inlet_margin_actual_mm':inlet_actual,'outlet_margin_actual_mm':outlet_actual,
            'span_mm':span,'effective_length_mm':effective,'opening_mm':1.0-d.h_mm,
            'margin_policy':'user-supplied; not validated as physical inlet/outlet development lengths'}


class Tests(unittest.TestCase):
    def test_all_counts_and_shapes(self):
        for n in range(2,9):
            for shape in SHAPES:
                with self.subTest(n=n,shape=shape):
                    result=check(Design(shape,n,3.34,.4471,.5916,4),1,1)
                    self.assertTrue(result['valid'],result)
                    self.assertEqual(len(result['walls']),n)
                    self.assertEqual(result['walls'][1]['attachment'],'TOP')
    def test_overlap(self):
        self.assertIn('baffles_touch_or_overlap',check(Design('TRI',3,3.34,.4,4,4),1,1)['errors'])
    def test_outlet(self):
        self.assertIn('insufficient_outlet_margin',check(Design('TRI',8,3.34,.4,.6,10),1,1)['errors'])
    def test_bad_count(self):
        for n in (0,1,9,3.5,True): self.assertFalse(check(Design('TRI',n,3.34,.4,.6,4),1,1)['valid'])
    def test_bad_data(self):
        for v in (float('nan'),0,-1): self.assertFalse(check(Design('TRI',3,v,.4,.6,4),1,1)['valid'])
    def test_height_and_legacy_gap(self):
        self.assertFalse(check(Design('TRI',3,3.34,.49,.6,4),1,1)['valid'])
        self.assertFalse(check(Design('TRI',3,3.34,.4,.6,.61),1,1)['valid'])
    def test_first_and_last_margin_independently(self):
        self.assertIn('insufficient_inlet_margin',check(Design('TRI',3,3.34,.4,.6,4),16,1)['errors'])
        self.assertIn('span_exceeds_effective_length',check(Design('TRI',8,3.34,.4,.6,7),1,1)['errors'])


if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful(): raise SystemExit(1)
    for n in range(2,9):
        data=check(Design('TRI',n,3.34,.4471,.5916,4),1,1)
        print(json.dumps({'N':n,'valid':data['valid'],'centers_mm':[x['center_mm'] for x in data['walls']],
                          'outlet_margin_mm':data['outlet_margin_actual_mm']}))
