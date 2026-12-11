from engine import *
import unittest

class TestLicensing(unittest.TestCase):
    def test_exact_matrix_entries(self):
        for matrix in MATRICES.values():
            ys,xs,z=matrix
            for i,y in enumerate(ys):
                for j,x in enumerate(xs):
                    self.assertAlmostEqual(interpolate(matrix,y,x),z[i][j])
    def test_interpolation(self):
        self.assertAlmostEqual(interpolate(MATRICES["Supply & demand"],200,10),4/3)
    def test_industry_limits(self):
        for name,(_,low,high,_) in INDUSTRIES.items():
            r=calculate(name,5,2,1,8,500,8,1,1,0)
            self.assertGreaterEqual(r["royalty"],low)
            self.assertLessEqual(r["royalty"],high)
    def test_buyout_matrix(self):
        ys,xs,z=BUYOUT
        for i,y in enumerate(ys):
            for j,x in enumerate(xs):
                self.assertAlmostEqual(buyout(y,x),z[i][j]*1e6)
    def test_taf(self):
        self.assertEqual([taf(y) for y in range(7)],[0,0,0,15000,30000,50000,50000])
        self.assertEqual(annual(5,1000000,2)[-1],50000)
        self.assertEqual(annual(5,10000000,2)[-1],200000)
    def test_windfalls(self):
        self.assertEqual(exit_windfall(14.99),375000)
        self.assertEqual(exit_windfall(15),750000)
        self.assertEqual(exit_windfall(35),750000)
        self.assertEqual(exit_windfall(35.01),1500000)

if __name__=="__main__":
    unittest.main()
