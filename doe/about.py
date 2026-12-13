"""About / scientific foundations of DoE Studio.

Content is tied to the code that actually exists. Method entries list implementing
modules and validation tests. Bibliographic items include DOI or stable URL only when
independently verified for this audit. Methods without a confidently matched source
keep citation_needed=True or status technical_review.
"""
from __future__ import annotations

import importlib.metadata as md
from pathlib import Path

from .i18n import T
from .version import __version__

ROOT = Path(__file__).resolve().parents[1]

# DOIs that appear in REFERENCES after verification in this audit. Tests assert that
# every DOI printed in About is a member of this set (no invented identifiers).
VERIFIED_DOIS = frozenset({
    "10.1080/00401706.1989.10488595",   # Lenth 1989
    "10.1080/01621459.1983.10478017",   # Duan 1983
    "10.1080/00224065.1980.11980968",   # Derringer & Suich 1980
    "10.1093/biomet/33.4.305",          # Plackett & Burman 1946
    "10.1080/00401706.1960.10489912",   # Box & Behnken 1960
    "10.1111/j.2517-6161.1964.tb00553.x",  # Box & Cox 1964
    "10.1016/0304-4076(81)90062-2",     # Koenker 1981
    "10.2307/1911963",                   # Breusch & Pagan 1979
    "10.1080/00401706.1966.10490377",   # McLean & Anderson 1966
    "10.1080/03610920008832606",        # Kowalski, Cornell & Vining 2000
    "10.1111/j.2517-6161.1958.tb00299.x",  # Scheffé 1958
    "10.1080/00401706.1977.10489493",   # Cook 1977
})


# --------------------------------------------------------------------------- #
# Inventory of implemented methods
# --------------------------------------------------------------------------- #
# status: verified | textbook | crosscheck | citation_needed | technical_review
# validation: short tags of evidence (test module::name or prose)

METHODS = [
    # Designs
    {"id": "full2", "group": "design",
     "modules": ["doe.designs.build_design", "doe.designs.two_level_full"],
     "refs": ["montgomery_dae", "nist_handbook"], "citation_needed": False,
     "status": "textbook",
     "validation": ["tests/test_core.py::test_filtration_rate_2_4",
                    "tests/test_integration.py::test_factorial_flow"]},
    {"id": "fullgen", "group": "design",
     "modules": ["doe.designs.build_design", "doe.designs.general_full_factorial"],
     "refs": ["montgomery_dae", "nist_handbook"], "citation_needed": False,
     "status": "technical_review",
     "validation": ["tests/test_core.py::test_design_sizes"]},
    {"id": "frac", "group": "design",
     "modules": ["doe.designs.build_design", "doe.designs.fractional_factorial"],
     "refs": ["montgomery_dae", "nist_handbook"], "citation_needed": False,
     "status": "textbook",
     "validation": ["tests/test_core.py::test_orthogonality_and_resolution"]},
    {"id": "pb", "group": "design",
     "modules": ["doe.designs.build_design", "doe.designs.plackett_burman"],
     "refs": ["plackett_burman_1946", "nist_handbook"], "citation_needed": False,
     "status": "verified",
     "validation": ["tests/test_core.py::test_orthogonality_and_resolution"]},
    {"id": "bbd", "group": "design",
     "modules": ["doe.designs.build_design", "doe.designs.box_behnken"],
     "refs": ["box_behnken_1960", "nist_handbook"], "citation_needed": False,
     "status": "verified",
     "validation": ["tests/test_core.py::test_design_sizes",
                    "tests/test_crosscheck.py::test_response_surface_matches_statsmodels"]},
    {"id": "ccd", "group": "design",
     "modules": ["doe.designs.build_design", "doe.designs.central_composite"],
     "refs": ["montgomery_dae", "nist_handbook"], "citation_needed": False,
     "status": "textbook",
     "validation": ["tests/test_core.py::test_ccd_chemical_yield"]},
    {"id": "dopt_process", "group": "design",
     "modules": ["doe.optimal.build_d_optimal", "doe.optimal.select_design", "doe.optimal.d_optimal"],
     "refs": ["fedorov_1972"], "citation_needed": False,
     "status": "technical_review",
     "validation": ["tests/test_core.py::test_d_optimal_finds_orthogonal_factorial",
                    "tests/test_core.py::test_blocked_d_optimal_is_orthogonal"]},
    {"id": "mixture_lattice", "group": "design",
     "modules": ["doe.mixture.build_mixture_design", "doe.mixture.simplex_lattice"],
     "refs": ["cornell_mixtures", "scheffe_1958", "nist_handbook"], "citation_needed": False,
     "status": "textbook",
     "validation": ["tests/test_core.py::test_yarn_elongation_mixture"]},
    {"id": "mixture_centroid", "group": "design",
     "modules": ["doe.mixture.build_mixture_design", "doe.mixture.simplex_centroid"],
     "refs": ["cornell_mixtures", "scheffe_1958", "nist_handbook"], "citation_needed": False,
     "status": "textbook",
     "validation": ["tests/test_core.py::test_mixture_process_crossed_model"]},
    {"id": "extreme_vertices", "group": "design",
     "modules": ["doe.mixture.extreme_vertices", "doe.mixture.mixture_candidates"],
     "refs": ["mclean_anderson_1966", "cornell_mixtures"], "citation_needed": False,
     "status": "verified",
     "validation": ["tests/test_core.py::test_extreme_vertices_and_mixture_dopt"]},
    {"id": "mixture_dopt", "group": "design",
     "modules": ["doe.mixture.build_mixture_design", "doe.optimal.select_design"],
     "refs": ["fedorov_1972", "mclean_anderson_1966"], "citation_needed": False,
     "status": "technical_review",
     "validation": ["tests/test_core.py::test_extreme_vertices_and_mixture_dopt"]},
    {"id": "augment", "group": "design",
     "modules": ["doe.augment.augment"], "refs": ["montgomery_dae"], "citation_needed": True,
     "status": "citation_needed",
     "validation": ["tests/test_core.py::test_augment_factorial_to_quadratic",
                    "tests/test_core.py::test_axial_and_foldover_augmentation"]},
    # Models / fitting
    {"id": "scheffe_models", "group": "model",
     "modules": ["doe.model.candidate_terms", "doe.model._mixture_terms"],
     "refs": ["scheffe_1958", "cornell_mixtures"], "citation_needed": False,
     "status": "verified",
     "validation": ["tests/test_core.py::test_yarn_elongation_mixture",
                    "tests/test_crosscheck.py::test_mixture_scheffe_matches_statsmodels"]},
    {"id": "combined_reduced", "group": "model",
     "modules": ["doe.model.candidate_terms"],
     "refs": ["kowalski_cornell_vining_2000"], "citation_needed": False,
     "status": "technical_review",
     "validation": ["tests/test_core.py::test_mixture_process_reduced_dopt_with_blocks"]},
    {"id": "ols_fit", "group": "model",
     "modules": ["doe.analysis.fit_model"],
     "refs": ["montgomery_dae", "numpy_docs", "scipy_docs"], "citation_needed": False,
     "status": "crosscheck",
     "validation": ["tests/test_crosscheck.py::test_response_surface_matches_statsmodels"]},
    {"id": "transforms_mean", "group": "model",
     "modules": ["doe.analysis.FitResult.predict", "doe.analysis.FitResult.predict_mean"],
     "refs": ["duan_1983"], "citation_needed": False,
     "status": "verified",
     "validation": ["tests/test_audit.py::test_back_transform_matches_statsmodels_on_log_scale",
                    "tests/test_audit.py::test_lognormal_simulation_median_mean_and_coverage"]},
    # Inference
    {"id": "type_iii_anova", "group": "inference",
     "modules": ["doe.analysis.fit_model"],
     "refs": ["montgomery_dae", "statsmodels_docs"], "citation_needed": False,
     "status": "crosscheck",
     "validation": ["tests/test_crosscheck.py::test_response_surface_matches_statsmodels"]},
    {"id": "lof_pure_error", "group": "inference",
     "modules": ["doe.analysis.fit_model"],
     "refs": ["montgomery_dae", "nist_handbook"], "citation_needed": False,
     "status": "crosscheck",
     "validation": ["tests/test_crosscheck.py::test_response_surface_matches_statsmodels",
                    "tests/test_core.py::test_ccd_chemical_yield"]},
    {"id": "intervals", "group": "inference",
     "modules": ["doe.analysis.FitResult.intervals"],
     "refs": ["montgomery_dae", "statsmodels_docs"], "citation_needed": False,
     "status": "crosscheck",
     "validation": ["tests/test_crosscheck.py::test_response_surface_matches_statsmodels"]},
    {"id": "lenth", "group": "inference",
     "modules": ["doe.analysis._lenth"],
     "refs": ["lenth_1989"], "citation_needed": False,
     "status": "verified",
     "validation": ["tests/test_crosscheck.py::test_lenth_matches_hand_calculation",
                    "tests/test_core.py::test_filtration_rate_2_4"]},
    # Diagnostics
    {"id": "vif", "group": "diagnostics",
     "modules": ["doe.analysis.fit_model", "doe.evaluate.evaluate_design"],
     "refs": ["statsmodels_docs"], "citation_needed": True,
     "status": "technical_review",
     "validation": ["tests/test_crosscheck.py::test_vif_matches_statsmodels"]},
    {"id": "box_cox", "group": "diagnostics",
     "modules": ["doe.analysis.box_cox"],
     "refs": ["box_cox_1964"], "citation_needed": False,
     "status": "technical_review",
     "validation": ["tests/test_crosscheck.py::test_box_cox_matches_statsmodels"]},
    {"id": "breusch_pagan", "group": "diagnostics",
     "modules": ["doe.analysis.breusch_pagan"],
     "refs": ["breusch_pagan_1979", "koenker_1981"], "citation_needed": False,
     "status": "verified",
     "validation": ["tests/test_audit.py::test_breusch_pagan_matches_statsmodels_and_detects_heteroscedasticity"]},
    {"id": "cook_leverage", "group": "diagnostics",
     "modules": ["doe.analysis.FitResult.residual_table"],
     "refs": ["cook_1977", "statsmodels_docs"], "citation_needed": False,
     "status": "crosscheck",
     "validation": ["tests/test_crosscheck.py::test_response_surface_matches_statsmodels"]},
    # Evaluation / optimization / interpretation
    {"id": "power_fds", "group": "evaluation",
     "modules": ["doe.evaluate.evaluate_design", "doe.evaluate.t_power"],
     "refs": ["montgomery_dae"], "citation_needed": True,
     "status": "technical_review",
     "validation": ["tests/test_crosscheck.py::test_power_matches_simulation",
                    "tests/test_audit.py::test_power_formulas_se_and_df_match_statsmodels"]},
    {"id": "desirability", "group": "optimization",
     "modules": ["doe.optimize.optimize_desirability_report", "doe.optimize.overall_desirability"],
     "refs": ["derringer_suich_1980", "nist_handbook"], "citation_needed": False,
     "status": "verified",
     "validation": ["tests/test_audit.py::test_reported_desirability_is_the_original_d",
                    "tests/test_audit.py::test_range_goal_finds_narrow_feasible_band"]},
    {"id": "interpretation", "group": "interpretation",
     "modules": ["doe.interpret.interpret"],
     "refs": ["nist_handbook"], "citation_needed": True,
     "status": "technical_review",
     "validation": ["tests/test_style.py::test_box_cox_interpret_and_evaluation"]},
]


# Bibliographic items. DOI/url only when verified. Books: no fabricated edition/ISBN.
REFERENCES = {
    "montgomery_dae": {
        "citation": (
            "Montgomery, D. C. Design and Analysis of Experiments. "
            "(Edition and year are not recorded in this repository. Worked examples and "
            "minimum-aberration generators are attributed to this text in doe/designs.py, "
            "tests/test_core.py and the READMEs.)"
        ),
        "doi": None,
        "url": None,
        "kind": "theory",
        "supports": ["full2", "fullgen", "frac", "ccd", "ols_fit", "type_iii_anova",
                     "lof_pure_error", "intervals", "power_fds", "augment"],
        "in_repo": ["doe/designs.py", "tests/test_core.py", "README Windows.md",
                    "README MacOS.md", "doe/evaluate.py"],
        "notes": "Primary textbook attribution for classical designs and several numerical examples. "
                 "Not independently re-verified against a specific print edition in this audit.",
    },
    "cornell_mixtures": {
        "citation": (
            "Cornell, J. A. Experiments with Mixtures: Designs, Models, and the Analysis of Mixture Data. "
            "(Edition and year are not recorded in this repository. Yarn-elongation / lattice examples "
            "are attributed to Cornell in tests/test_core.py and the READMEs.)"
        ),
        "doi": None,
        "url": None,
        "kind": "theory",
        "supports": ["mixture_lattice", "mixture_centroid", "extreme_vertices", "scheffe_models"],
        "in_repo": ["tests/test_core.py", "README Windows.md", "README MacOS.md",
                    "tests/test_crosscheck.py"],
        "notes": "Textbook attribution for mixture examples; Scheffé polynomials are also cited separately.",
    },
    "nist_handbook": {
        "citation": (
            "NIST/SEMATECH. e-Handbook of Statistical Methods. Chapter 5, Process Improvement "
            "(experimental design, analysis, mixtures, desirability). "
            "Stable URL: https://www.itl.nist.gov/div898/handbook/pri/pri.htm "
            "(handbook home / DOI guidance: https://www.itl.nist.gov/div898/handbook/)."
        ),
        "doi": None,
        "url": "https://www.itl.nist.gov/div898/handbook/pri/pri.htm",
        "kind": "handbook",
        "supports": ["full2", "fullgen", "frac", "pb", "bbd", "ccd", "mixture_lattice",
                     "mixture_centroid", "lof_pure_error", "desirability", "interpretation"],
        "in_repo": [],
        "notes": "Background handbook. Listed only as a candidate authoritative source for concepts; "
                 "DoE Studio formulas are not claimed to be copied from NIST pages.",
    },
    "lenth_1989": {
        "citation": (
            "Lenth, R. V. (1989). Quick and Easy Analysis of Unreplicated Factorials. "
            "Technometrics, 31(4), 469–473. "
            "https://doi.org/10.1080/00401706.1989.10488595"
        ),
        "doi": "10.1080/00401706.1989.10488595",
        "url": "https://doi.org/10.1080/00401706.1989.10488595",
        "kind": "theory",
        "supports": ["lenth"],
        "in_repo": ["doe/analysis.py", "tests/test_crosscheck.py"],
        "notes": "PSE formula in doe.analysis._lenth matches the median-based PSE with s0 and 2.5·s0 trim; "
                 "df = m/3 as commonly used with this method.",
    },
    "duan_1983": {
        "citation": (
            "Duan, N. (1983). Smearing Estimate: A Nonparametric Retransformation Method. "
            "Journal of the American Statistical Association, 78(383), 605–610. "
            "https://doi.org/10.1080/01621459.1983.10478017"
        ),
        "doi": "10.1080/01621459.1983.10478017",
        "url": "https://doi.org/10.1080/01621459.1983.10478017",
        "kind": "theory",
        "supports": ["transforms_mean"],
        "in_repo": ["doe/analysis.py"],
        "notes": "Used for predict_mean(..., estimand='smearing'). Parametric log/sqrt mean formulas "
                 "are separate and assume normality on the transformed scale.",
    },
    "derringer_suich_1980": {
        "citation": (
            "Derringer, G., & Suich, R. (1980). Simultaneous Optimization of Several Response Variables. "
            "Journal of Quality Technology, 12(4), 214–219. "
            "https://doi.org/10.1080/00224065.1980.11980968"
        ),
        "doi": "10.1080/00224065.1980.11980968",
        "url": "https://doi.org/10.1080/00224065.1980.11980968",
        "kind": "theory",
        "supports": ["desirability"],
        "in_repo": ["doe/optimize.py"],
        "notes": "Individual d and overall geometric-mean D. Numerical search heuristics are computational, "
                 "not part of the 1980 paper.",
    },
    "plackett_burman_1946": {
        "citation": (
            "Plackett, R. L., & Burman, J. P. (1946). The Design of Optimum Multifactorial Experiments. "
            "Biometrika, 33(4), 305–325. "
            "https://doi.org/10.1093/biomet/33.4.305"
        ),
        "doi": "10.1093/biomet/33.4.305",
        "url": "https://doi.org/10.1093/biomet/33.4.305",
        "kind": "theory",
        "supports": ["pb"],
        "in_repo": ["doe/designs.py"],
        "notes": "Original PB screening designs. Implementation uses Hadamard/Sylvester and cyclic generators; "
                 "orthogonality X'X = nI is tested, not a page-by-page table match to 1946.",
    },
    "box_behnken_1960": {
        "citation": (
            "Box, G. E. P., & Behnken, D. W. (1960). Some New Three Level Designs for the Study of "
            "Quantitative Variables. Technometrics, 2(4), 455–475. "
            "https://doi.org/10.1080/00401706.1960.10489912"
        ),
        "doi": "10.1080/00401706.1960.10489912",
        "url": "https://doi.org/10.1080/00401706.1960.10489912",
        "kind": "theory",
        "supports": ["bbd"],
        "in_repo": ["doe/designs.py"],
        "notes": "Construction by pairwise (±1,±1) edges with others at 0 matches the classical BBD pattern; "
                 "no published numerical example from the 1960 paper is hard-coded in tests.",
    },
    "box_cox_1964": {
        "citation": (
            "Box, G. E. P., & Cox, D. R. (1964). An Analysis of Transformations. "
            "Journal of the Royal Statistical Society: Series B, 26(2), 211–243. "
            "https://doi.org/10.1111/j.2517-6161.1964.tb00553.x"
        ),
        "doi": "10.1111/j.2517-6161.1964.tb00553.x",
        "url": "https://doi.org/10.1111/j.2517-6161.1964.tb00553.x",
        "kind": "theory",
        "supports": ["box_cox"],
        "in_repo": ["doe/analysis.py"],
        "notes": "Family of power transforms. Implementation uses a discrete λ grid and an SSE-based interval "
                 "aligned with statsmodels in tests; exact likelihood profile / CI construction vs the 1964 "
                 "paper remains technical_review.",
    },
    "breusch_pagan_1979": {
        "citation": (
            "Breusch, T. S., & Pagan, A. R. (1979). A Simple Test for Heteroscedasticity and Random "
            "Coefficient Variation. Econometrica, 47(5), 1287–1294. "
            "https://doi.org/10.2307/1911963"
        ),
        "doi": "10.2307/1911963",
        "url": "https://doi.org/10.2307/1911963",
        "kind": "theory",
        "supports": ["breusch_pagan"],
        "in_repo": ["doe/analysis.py"],
        "notes": "Original LM heteroscedasticity test. Runtime uses the Koenker studentized form.",
    },
    "koenker_1981": {
        "citation": (
            "Koenker, R. (1981). A Note on Studentizing a Test for Heteroscedasticity. "
            "Journal of Econometrics, 17(1), 107–112. "
            "https://doi.org/10.1016/0304-4076(81)90062-2"
        ),
        "doi": "10.1016/0304-4076(81)90062-2",
        "url": "https://doi.org/10.1016/0304-4076(81)90062-2",
        "kind": "theory",
        "supports": ["breusch_pagan"],
        "in_repo": ["doe/analysis.py", "tests/test_audit.py"],
        "notes": "Studentized LM = n·R² of e² on X; compared to statsmodels het_breuschpagan(..., robust=True).",
    },
    "mclean_anderson_1966": {
        "citation": (
            "McLean, R. A., & Anderson, V. L. (1966). Extreme Vertices Design of Mixture Experiments. "
            "Technometrics, 8(3), 447–454. "
            "https://doi.org/10.1080/00401706.1966.10490377"
        ),
        "doi": "10.1080/00401706.1966.10490377",
        "url": "https://doi.org/10.1080/00401706.1966.10490377",
        "kind": "theory",
        "supports": ["extreme_vertices", "mixture_dopt"],
        "in_repo": ["doe/mixture.py"],
        "notes": "Named in doe.mixture.extreme_vertices docstring. Vertex enumeration is tested for "
                 "feasibility/sum constraints, not against a published 1966 table.",
    },
    "kowalski_cornell_vining_2000": {
        "citation": (
            "Kowalski, S. M., Cornell, J. A., & Vining, G. G. (2000). A New Model and Class of Designs "
            "for Mixture Experiments with Process Variables. Communications in Statistics — Theory and "
            "Methods, 29(9–10), 2255–2280. "
            "https://doi.org/10.1080/03610920008832606"
        ),
        "doi": "10.1080/03610920008832606",
        "url": "https://doi.org/10.1080/03610920008832606",
        "kind": "theory",
        "supports": ["combined_reduced"],
        "in_repo": ["doe/model.py"],
        "notes": "Comment in doe/model.py names Kowalski, Cornell & Vining for the reduced (+) combined model. "
                 "Term list equivalence to the 2000 paper was not line-checked in this audit "
                 "(status technical_review).",
    },
    "scheffe_1958": {
        "citation": (
            "Scheffé, H. (1958). Experiments with Mixtures. "
            "Journal of the Royal Statistical Society: Series B, 20(2), 344–360. "
            "https://doi.org/10.1111/j.2517-6161.1958.tb00299.x"
        ),
        "doi": "10.1111/j.2517-6161.1958.tb00299.x",
        "url": "https://doi.org/10.1111/j.2517-6161.1958.tb00299.x",
        "kind": "theory",
        "supports": ["scheffe_models", "mixture_lattice", "mixture_centroid"],
        "in_repo": ["doe/model.py"],
        "notes": "Canonical Scheffé polynomials without intercept under ∑x_i = 1.",
    },
    "cook_1977": {
        "citation": (
            "Cook, R. D. (1977). Detection of Influential Observation in Linear Regression. "
            "Technometrics, 19(1), 15–18. "
            "https://doi.org/10.1080/00401706.1977.10489493"
        ),
        "doi": "10.1080/00401706.1977.10489493",
        "url": "https://doi.org/10.1080/00401706.1977.10489493",
        "kind": "theory",
        "supports": ["cook_leverage"],
        "in_repo": ["doe/analysis.py", "doe/interpret.py"],
        "notes": "Cook's distance formula. UI threshold Cook > 1 is a software heuristic, not stated as "
                 "a universal cutoff in the 1977 paper.",
    },
    "fedorov_1972": {
        "citation": (
            "Fedorov, V. V. (1972). Theory of Optimal Experiments. Academic Press, New York. "
            "ISBN 0-12-250750-9. (English translation of Теория оптимального эксперимента, 1969.) "
            "No DOI recorded for the monograph in this audit."
        ),
        "doi": None,
        "url": None,
        "kind": "theory",
        "supports": ["dopt_process", "mixture_dopt"],
        "in_repo": ["doe/optimal.py"],
        "notes": "Named foundation for D-optimal exchange. The runtime algorithm is a multi-start discrete "
                 "row-exchange with ridge regularization; equivalence to a specific published algorithm "
                 "listing remains technical_review.",
    },
    "numpy_docs": {
        "citation": (
            "Harris, C. R., et al. / NumPy Developers. NumPy documentation "
            "(linear algebra: numpy.linalg.pinv, svd/rank utilities). "
            "https://numpy.org/doc/"
        ),
        "doi": None,
        "url": "https://numpy.org/doc/",
        "kind": "computational",
        "supports": ["ols_fit"],
        "in_repo": [],
        "notes": "Runtime numerical engine for OLS via pseudoinverse — not a statistical theory reference.",
    },
    "scipy_docs": {
        "citation": (
            "Virtanen, P., et al. / SciPy Developers. SciPy documentation "
            "(distributions, Shapiro–Wilk, noncentral t/F used in power). "
            "https://docs.scipy.org/doc/scipy/"
        ),
        "doi": None,
        "url": "https://docs.scipy.org/doc/scipy/",
        "kind": "computational",
        "supports": ["ols_fit", "power_fds", "interpretation"],
        "in_repo": [],
        "notes": "Runtime for probability functions and Shapiro–Wilk in interpretation.",
    },
    "statsmodels_docs": {
        "citation": (
            "Seabold, S., & Perktold, J. / statsmodels Developers. statsmodels documentation "
            "(OLS, ANOVA, influence, VIF, Box–Cox helpers, Breusch–Pagan). "
            "https://www.statsmodels.org/stable/index.html — "
            "used in this project only for independent reference tests, not at application runtime."
        ),
        "doi": None,
        "url": "https://www.statsmodels.org/stable/index.html",
        "kind": "validation_tool",
        "supports": ["ols_fit", "type_iii_anova", "intervals", "vif", "cook_leverage", "box_cox"],
        "in_repo": ["tests/test_crosscheck.py", "tests/test_audit.py", "tests/test_integration.py",
                    "requirements-dev.txt"],
        "notes": "Development/testing dependency only.",
    },
}


RUNTIME_PACKAGES = ["numpy", "pandas", "scipy", "plotly", "streamlit", "openpyxl"]
DEV_PACKAGES = ["statsmodels", "patsy", "formulaic"]


def _resolve(path: str):
    """Return the attribute for 'pkg.mod.attr' or 'pkg.mod.Class.method'."""
    import importlib
    parts = path.split(".")
    last_err: Exception | None = None
    for i in range(len(parts), 0, -1):
        try:
            obj = importlib.import_module(".".join(parts[:i]))
            for p in parts[i:]:
                obj = getattr(obj, p)
            return obj
        except (ModuleNotFoundError, AttributeError) as exc:
            last_err = exc
    raise last_err  # type: ignore[misc]


def verify_methods() -> list[str]:
    """Return error messages for inventory entries that do not match the code."""
    errors = []
    for m in METHODS:
        for path in m["modules"]:
            try:
                _resolve(path)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{m['id']}: cannot resolve {path} ({exc})")
        for rid in m["refs"]:
            if rid not in REFERENCES:
                errors.append(f"{m['id']}: unknown reference id {rid}")
            elif m["id"] not in REFERENCES[rid]["supports"]:
                errors.append(f"{m['id']}: not listed under REFERENCES[{rid}].supports")
        for rid, ref in REFERENCES.items():
            for f in ref.get("in_repo") or []:
                if not (ROOT / f).exists():
                    errors.append(f"reference {rid}: missing file {f}")
            doi = ref.get("doi")
            if doi and doi not in VERIFIED_DOIS:
                errors.append(f"reference {rid}: DOI {doi} not in VERIFIED_DOIS")
            if doi and doi not in (ref.get("citation") or ""):
                errors.append(f"reference {rid}: DOI not printed in citation text")
    return errors


def package_versions(names: list[str]) -> dict[str, str]:
    out = {}
    for name in names:
        try:
            out[name] = md.version(name)
        except md.PackageNotFoundError:
            out[name] = "not installed"
    return out


def citation_gaps() -> list[str]:
    return [m["id"] for m in METHODS if m["citation_needed"]]


def technical_review_items() -> list[str]:
    return [m["id"] for m in METHODS if m.get("status") == "technical_review"]


def about_markdown() -> str:
    """Full About text in the current UI language."""
    rt = package_versions(RUNTIME_PACKAGES)
    dev = package_versions(DEV_PACKAGES)
    gaps = citation_gaps()
    review = technical_review_items()

    def bullet_methods(group: str) -> str:
        lines = []
        for m in METHODS:
            if m["group"] != group:
                continue
            mods = ", ".join(f"`{x}`" for x in m["modules"])
            refs = ", ".join(m["refs"]) if m["refs"] else "—"
            val = "; ".join(m.get("validation") or []) or "—"
            flag = ""
            if m["citation_needed"]:
                flag = T(" — **citação incompleta / revisão técnica**",
                         " — **incomplete citation / technical review**")
            elif m.get("status") == "technical_review":
                flag = T(" — **revisão técnica** (fonte citada; correspondência fórmula↔código ainda limitada)",
                         " — **technical review** (source cited; formula↔code match still limited)")
            lines.append(
                f"- **{m['id']}**{flag}: {mods}\n"
                + T(f"  Referências: {refs}. Validação: {val}.",
                    f"  References: {refs}. Validation: {val}.")
            )
        return "\n".join(lines)

    def ref_block() -> str:
        lines = []
        for rid, ref in REFERENCES.items():
            supports = ", ".join(ref["supports"])
            kind = ref.get("kind", "")
            lines.append(
                f"- **{rid}** [{kind}]: {ref['citation']}\n  "
                + T(f"Métodos: {supports}.", f"Methods: {supports}.")
            )
            if ref.get("notes"):
                lines.append(T(f"  Nota: {ref['notes']}", f"  Note: {ref['notes']}"))
        if gaps:
            lines.append(T(
                "\nMétodos com **citação incompleta** (marcados no inventário): "
                f"{', '.join(gaps)}. Não inventamos DOI, edição ou resultados de validação.",
                "\nMethods with **incomplete citation** (flagged in the inventory): "
                f"{', '.join(gaps)}. No DOI, edition or validation result was invented."))
        if review:
            lines.append(T(
                f"\nItens em **revisão técnica** (fonte presente, mas correspondência detalhada pendente): "
                f"{', '.join(review)}.",
                f"\nItems under **technical review** (source present, detailed match pending): "
                f"{', '.join(review)}."))
        return "\n".join(lines)

    rt_lines = "\n".join(f"- `{n}` {v}" for n, v in rt.items())
    dev_lines = "\n".join(f"- `{n}` {v}" for n, v in dev.items())

    return T(f"""
# Sobre o DoE Studio

**Versão do aplicativo:** {__version__}

## 1. Sobre o software

O DoE Studio é um aplicativo local (Streamlit) para **planejamento e análise de experimentos**:
fatoriais, Plackett–Burman, Box–Behnken, composto central (CCD), D-ótimo, misturas (simplex e
vértices extremos), mistura + processo, blocos, ANOVA, equações, gráficos, diagnóstico de resíduos,
Box–Cox e otimização por desejabilidade. Os cálculos ficam em `doe/`; a interface em `app.py`.

Esta seção documenta o que o código **realmente faz**, com apontadores a módulos, referências
verificadas e testes. Relatório interno detalhado: `docs/SCIENTIFIC_AUDIT.md`.

## 2. Métodos de planejamento experimental

{bullet_methods("design")}

## 3. Modelos estatísticos e cálculos

{bullet_methods("model")}

- **Processo:** linear, 2FI, quadrático, fatorial completo (`doe.model.MODEL_ORDERS`).
- **Mistura:** Scheffé linear / quadrático / cúbico especial / cúbico (`doe.model.MIXTURE_ORDERS`).
- **Combinado:** cruzado (`*`) ou reduzido (`+`; Kowalski, Cornell & Vining 2000 — correspondência
  termo a termo em revisão técnica).
- **Codificação:** numéricos em [−1, +1]; categóricos com contraste de efeitos (soma zero);
  misturas em pseudo-componentes quando há limites.
- **Ajuste:** mínimos quadrados via `numpy.linalg.pinv` em `fit_model` (escala transformada).
- **Previsão:** `predict` = mediana condicional após retransformação monótona; `predict_mean`
  oferece smearing (Duan 1983) ou fórmula normal.

## 4. Inferência estatística

{bullet_methods("inference")}

ANOVA Type III por termo (GLH), falta de ajuste vs erro puro (quando há réplicas), R² / R²
ajustado / R² predito (PRESS), precisão adequada, intervalos de confiança e de previsão, e
método de Lenth (1989) em modelos saturados elegíveis.

## 5. Diagnóstico do modelo

{bullet_methods("diagnostics")}

Resíduos studentizados, alavanca, distância de Cook, VIF (aviso se > 10 — limiar heurístico),
Box–Cox (grade de λ e IC baseado em SSE), Breusch–Pagan na forma studentizada de Koenker
(LM = n·R² de e² em X). Shapiro–Wilk dos resíduos studentizados só na interpretação
(`doe.interpret`), via SciPy.

## 6. Avaliação do planejamento e otimização

{bullet_methods("evaluation")}

{bullet_methods("optimization")}

Poder (convenções `range` / `half`), VIF e curva FDS em `doe.evaluate`. Desejabilidade
Derringer–Suich (1980) em `doe.optimize` (média geométrica ponderada; a busca numérica é
heurística e não garante ótimo global contínuo).

## 7. Guia de interpretação automática

{bullet_methods("interpretation")}

Regras executáveis em `doe.interpret.interpret` (α do ajuste; gap R² ajustado − R² predito ≤ 0,2
e R² predito > 0,5; precisão adequada **> 4**; |resíduo studentizado| > 3; Cook > 1;
Shapiro–Wilk com p < 0,05). São **heurísticas de software**, não substituto de julgamento
estatístico. O limiar de precisão adequada igual a 4 gera aviso (não sucesso).

## 8. Referências científicas

{ref_block()}

## 9. Dependências de software

**Tempo de execução** (`requirements.txt`) — motores numéricos e interface, **não** a teoria:

{rt_lines}

Papéis: NumPy/SciPy/pandas — álgebra e estatística numérica; Plotly — gráficos; Streamlit —
interface; openpyxl — Excel.

**Somente testes de referência** (`requirements-dev.txt`; **não** usados pelo aplicativo em uso
normal):

{dev_lines}

O statsmodels (com patsy/formulaic) serve para confrontar ANOVA, coeficientes, VIF, Box–Cox etc.
número a número. Ele **não** é a biblioteca de ajuste do aplicativo.

## 10. Validação e testes

Distinguimos:

1. **Testes automatizados de software** — regressão, interface, portabilidade.
2. **Confrontos numéricos independentes** — `tests/test_crosscheck.py` e partes de
   `tests/test_audit.py` / `tests/test_integration.py` vs statsmodels (matriz própria via patsy)
   e simulação Monte Carlo.
3. **Exemplos de livro** — `tests/test_core.py` vs valores publicados atribuídos a Montgomery /
   Cornell nos comentários dos testes (ex.: filtragem 2⁴, CCD rendimento, elongação de fios).

Isso **não** constitui, por si só, validação formal regulatória nem revisão por pares do
software como produto. Detalhes, lacunas e plano de validação: `docs/SCIENTIFIC_AUDIT.md`.

Suítes: `test_core`, `test_crosscheck`, `test_style`, `test_app`, `test_audit`,
`test_integration`, `test_about`, `test_project`, `test_portability`. Executor: `tests/run_all.py`.

## 11. Limitações e pressupostos

- Inferência clássica assume, em geral, erros iid, variância constante e (para alguns
  intervalos) normalidade na escala de ajuste; diagnósticos avisam, mas não corrigem.
- Em ajuste exato ou resposta constante, t/p/EP/intervalos ficam indefinidos (NaN) com aviso.
- D-ótimo e otimização por desejabilidade são buscas locais/heurísticas; ótimo global não é
  garantido (exceto enumeração categórica ≤ 256 combinações).
- Retransformação direta estima a **mediana**; a média exige smearing ou hipótese normal.
- Projetos `.doestudio` gravados com outra versão do app ou de bibliotecas numéricas podem
  diferir na última casa decimal; o arquivo registra versões quando disponíveis.
- Interpretação automática usa limiares fixos; revise sempre ANOVA, resíduos e contexto.
- Edição/ano de Montgomery e Cornell **não** estão registrados neste repositório.

## 12. Arquivos de projeto

O formato nativo `.doestudio` (esquema versionado) guarda o estado do experimento. Ver a
barra lateral (**Novo / Abrir / Salvar / Salvar como**) e a seção correspondente do README.
""", f"""
# About DoE Studio

**Application version:** {__version__}

## 1. About the software

DoE Studio is a local Streamlit application for **design and analysis of experiments**:
factorials, Plackett–Burman, Box–Behnken, central composite (CCD), D-optimal, mixtures
(simplex and extreme vertices), mixture + process, blocking, ANOVA, equations, charts,
residual diagnostics, Box–Cox and desirability optimization. Calculations live in `doe/`;
the UI in `app.py`.

This section documents what the code **actually does**, with module pointers, verified
references and tests. Detailed internal report: `docs/SCIENTIFIC_AUDIT.md`.

## 2. Experimental design methods

{bullet_methods("design")}

## 3. Statistical models and calculations

{bullet_methods("model")}

- **Process:** linear, 2FI, quadratic, full factorial (`doe.model.MODEL_ORDERS`).
- **Mixture:** Scheffé linear / quadratic / special cubic / cubic (`doe.model.MIXTURE_ORDERS`).
- **Combined:** crossed (`*`) or reduced (`+`; Kowalski, Cornell & Vining 2000 — term-by-term
  match under technical review).
- **Coding:** numeric on [−1, +1]; categorical effect (sum-to-zero) coding; mixtures in
  pseudo-components when bounds apply.
- **Fitting:** least squares via `numpy.linalg.pinv` in `fit_model` (transformed scale).
- **Prediction:** `predict` = conditional median after monotone back-transform; `predict_mean`
  offers smearing (Duan 1983) or a normal formula.

## 4. Statistical inference

{bullet_methods("inference")}

Type III ANOVA by term (GLH), lack of fit vs pure error (when replicates exist), R² / adjusted /
predicted R² (PRESS), adequate precision, confidence and prediction intervals, and Lenth's
method (1989) for eligible saturated models.

## 5. Model diagnostics

{bullet_methods("diagnostics")}

Studentized residuals, leverage, Cook's distance, VIF (warn if > 10 — heuristic threshold),
Box–Cox (λ grid and SSE-based CI), Breusch–Pagan in Koenker's studentized form
(LM = n·R² of e² on X). Shapiro–Wilk on studentized residuals is used only in
**interpretation** (`doe.interpret`), via SciPy.

## 6. Design evaluation and optimization

{bullet_methods("evaluation")}

{bullet_methods("optimization")}

Power (`range` / `half` conventions), VIF and FDS curve in `doe.evaluate`. Derringer–Suich
(1980) desirability in `doe.optimize` (weighted geometric mean; numerical search is heuristic
and does not guarantee a continuous global optimum).

## 7. Automatic interpretation guide

{bullet_methods("interpretation")}

Executable rules in `doe.interpret.interpret` (fit α; adjusted − predicted R² gap ≤ 0.2 and
predicted R² > 0.5; adequate precision **> 4**; |studentized residual| > 3; Cook > 1;
Shapiro–Wilk p < 0.05). These are **software heuristics**, not a substitute for statistical
judgement. Adequate precision equal to 4 yields a warning (not success).

## 8. Scientific references

{ref_block()}

## 9. Software dependencies

**Runtime** (`requirements.txt`) — numerical engines and UI, **not** the theory:

{rt_lines}

Roles: NumPy/SciPy/pandas — numerical linear algebra and statistics; Plotly — charts;
Streamlit — UI; openpyxl — Excel.

**Reference tests only** (`requirements-dev.txt`; **not** used by the app in normal use):

{dev_lines}

statsmodels (with patsy/formulaic) is used to cross-check ANOVA, coefficients, VIF, Box–Cox
and so on, number by number. It is **not** the application's fitting library.

## 10. Validation and testing

We distinguish:

1. **Automated software tests** — regression, UI, portability.
2. **Independent numerical comparisons** — `tests/test_crosscheck.py` and parts of
   `tests/test_audit.py` / `tests/test_integration.py` vs statsmodels (its own patsy matrices)
   and Monte Carlo simulation.
3. **Textbook examples** — `tests/test_core.py` vs published values attributed to Montgomery /
   Cornell in the test comments (e.g. 2⁴ filtration, CCD yield, yarn elongation).

This alone is **not** formal regulatory validation or peer review of the software as a product.
Details, gaps and validation plan: `docs/SCIENTIFIC_AUDIT.md`.

Suites: `test_core`, `test_crosscheck`, `test_style`, `test_app`, `test_audit`,
`test_integration`, `test_about`, `test_project`, `test_portability`. Runner: `tests/run_all.py`.

## 11. Limitations and assumptions

- Classical inference generally assumes iid errors, constant variance and (for some intervals)
  normality on the fitting scale; diagnostics warn but do not correct.
- Under exact fit or a constant response, t/p/SE/intervals are undefined (NaN) with a warning.
- D-optimal search and desirability optimization are local/heuristic; a continuous global
  optimum is not guaranteed (except categorical enumeration ≤ 256 combinations).
- Direct back-transformation estimates the **median**; the mean needs smearing or a normal assumption.
- `.doestudio` projects saved with another app or library version may differ in the last decimal
  place; the file records versions when available.
- Automatic interpretation uses fixed thresholds; always review ANOVA, residuals and context.
- Montgomery and Cornell edition/year are **not** recorded in this repository.

## 12. Project files

The native `.doestudio` format (versioned schema) stores the experiment state. See the
sidebar (**New / Open / Save / Save as**) and the matching README section.
""")
