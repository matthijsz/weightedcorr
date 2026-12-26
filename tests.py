import sys
sys.path.insert(0, ".")
import unittest
import pandas as pd
import numpy as np
from scipy.stats import spearmanr, rankdata
from WeightedCorr import WeightedCorr


def get_weighted_rank(x, w):
    x_rank = rankdata(x, method="average")

    a, b = [], []
    for i in range(len(x_rank)):
        curr_rank = x_rank[i]
        up_to_curr = x_rank < curr_rank
        sum_w = np.sum(w[up_to_curr])
        a.append(sum_w)

        tied_with_curr = x_rank == curr_rank
        n = np.sum(tied_with_curr)
        mean_w = np.mean(w[tied_with_curr])
        b.append(mean_w*(n+1)/2)

    return np.array(a) + np.array(b)


class TestUnweighted(unittest.TestCase):
    def test_unweighted(self):
        # create 2 gaussians centered at different locations
        z1 = np.random.randn(1000, 2) + 2
        z2 = np.random.randn(1000, 2) - 2 

        # concatenate
        z = np.concatenate([z1, z2], axis=0)

        scipy_result = spearmanr(z).correlation
    
        w = np.ones(len(z))    
        result = WeightedCorr(
            x=pd.Series(z[:, 0]),
            y=pd.Series(z[:, 1]),
            w=pd.Series(w)
        )(method="spearman")

        self.assertAlmostEqual(scipy_result, result)



class TestWeighted(unittest.TestCase):
    def test_weighted(self):
        z1 = np.random.randn(1000, 2) + 2
        z2 = np.random.randn(1000, 2) - 2
        # make some values tied
        z2[10:100, 1] = 1.5
        z = np.concatenate([z1, z2], axis=0)

        w = np.arange(1, len(z)+1)
        # make it so there are duplicate values
        w[::2] = w[1::2]

        wx = get_weighted_rank(z[:, 0], w)
        wy = get_weighted_rank(z[:, 1], w)

        wx_bar = np.sum(w*wx)/np.sum(w)
        wy_bar = np.sum(w*wy)/np.sum(w)

        numerator = np.sum(w*(wx-wx_bar)*(wy-wy_bar))
        denominator = np.sqrt(np.sum(w*((wx-wx_bar)**2))*np.sum(w*((wy-wy_bar)**2)))

        correct_result = numerator/denominator

        result = WeightedCorr(
            x=pd.Series(z[:, 0]),
            y=pd.Series(z[:, 1]),
            w=pd.Series(w)
        )(method="spearman")

        self.assertAlmostEqual(correct_result, result)


class TestPairwiseComplete(unittest.TestCase):
    def test_matrix_uses_each_pairs_observations(self):
        df = pd.DataFrame({
            "x": [1, 2, 3, 4, 9],
            "y": [1, 2, 3, np.nan, 0],
            "z": [4, 3, 2, -5, 6],
            "w": [1, 1, 1, 10, np.nan],
        }, index=[2, 2, 5, 8, 9])
        for method in ("pearson", "spearman"):
            with self.subTest(method=method):
                result = WeightedCorr(df=df, wcol="w")(method)
                self.assertAlmostEqual(result.loc["x", "y"], 1)
                self.assertAlmostEqual(result.loc["y", "z"], -1)
                # The fourth row still contributes to x vs z.
                xz = WeightedCorr(xyw=df[["x", "z", "w"]])(method)
                self.assertAlmostEqual(result.loc["x", "z"], xz)
                np.testing.assert_allclose(np.diag(result), 1)
                pd.testing.assert_frame_equal(result, result.T)
                nullable = df.astype({"w": "Float64"})
                pd.testing.assert_frame_equal(WeightedCorr(df=nullable, wcol="w")(method), result)

    def test_missing_after_numeric_conversion(self):
        df = pd.DataFrame({"x": [1, 2, 3, 4], "y": ["3", "2", "1", "missing"],
                           "w": [1, 1, 1, 10]})
        for method in ("pearson", "spearman"):
            with self.subTest(method=method):
                self.assertAlmostEqual(WeightedCorr(xyw=df)(method), -1)
                self.assertAlmostEqual(WeightedCorr(df=df, wcol="w")(method).loc["x", "y"], -1)

    def test_no_variation_after_dropping_missing_rows(self):
        df = pd.DataFrame({"x": [-3, -3, 1], "y": [1, 2, np.nan],
                           "z": [np.nan, np.nan, 2], "w": [0.1, 0.4, 1]})
        for method in ("pearson", "spearman"):
            with self.subTest(method=method):
                result = WeightedCorr(df=df, wcol="w")(method)
                self.assertTrue(np.isnan(result.loc["x", "y"]))
                self.assertTrue(np.isnan(result.loc["y", "z"]))
                self.assertAlmostEqual(result.loc["x", "x"], 1)
