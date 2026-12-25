# Methods

## Study design and targets

The study covers Aman rice, Boro rice, wheat, maize and potato. The recommendation
module classifies a district–crop–season record into the area-weighted dominant BARC
suitability class (1 most suitable; 4 least suitable). The yield module predicts
district crop yield in tonnes/hectare. It does not predict production directly.
Scenario production is calculated only after prediction as forecast yield ×
user-specified area.

## Data construction

BBS district area and production tables from official yearbooks are machine
extracted using registered pages. Area is standardized to hectares and production
to metric tonnes. Canonical yield is:

`yield_t_ha = production_tonnes / area_ha`

Non-positive area or implausible yield rows remain in the audit panel but are
excluded from training. No official observations are interpolated. District/crop
names and historical spellings are normalized deterministically.

BARC upazila suitability rows are aggregated to district–crop–season using mapped
area. SoilGrids mean 0–30 cm values are depth-weighted from 0–5, 5–15 and 15–30 cm.
NASA POWER daily variables are aggregated within national BARC/AFACI crop windows:
Aman (Jun–Dec), Boro (previous Nov–May), wheat (previous Nov–Mar), potato
(previous Nov–Feb), maize Rabi (previous Oct 15–Apr) and Kharif-I (Feb 15–Jun 15).
The BBS total-maize record uses the combined Oct 15–Jun 15 window.

## Forecast definitions and leakage control

The strict forecast is one harvest year ahead. Inputs are crop, division, season,
static location/soil, harvest year, previous yield and its year gap. Target-year
area, production, yield and observed growing-season weather are forbidden.

Two retrospective RQ3 hindcasts are also evaluated: weather-only and combined
(strict features plus observed seasonal weather). They cannot be called pre-season
forecasts unless genuine forecast-weather values are supplied at an explicit issue date.

## Model selection

Recommendation candidates: majority baseline, logistic regression, decision tree,
random forest, extra trees, gradient boosting and SVM. A 13-district holdout is
locked before selection. The remaining districts use five-fold stratified grouped
CV; macro-F1 selects the model.

Yield candidates: crop-mean and previous-yield baselines, linear regression, Ridge,
decision tree, random forest, extra trees, gradient boosting, histogram gradient
boosting and XGBoost. Expanding-window validation years select each feature-mode
model by mean RMSE. Year 2024 is opened once as the locked test and 2025 is a later
untouched temporal confirmation. Neither selects the model.

## Evaluation and uncertainty

Recommendation reports accuracy, balanced accuracy, macro/weighted F1, log loss,
10-bin calibration error, confusion matrix and crop-level results. Yield reports
MAE, RMSE, R², MAPE, bias, crop-level errors and retrospective area-weighted
national production error. District bootstrap resampling gives 95% metric
intervals. Absolute rolling-validation residuals calibrate 90% conformal prediction
intervals; coverage is empirical, not guaranteed.

## Explainability and sensitivity

Permutation importance is calculated on locked test data. SHAP TreeExplainer
produces global mean absolute contributions and row-level top contributions for the
selected tree pipelines. Weather sensitivity perturbs one observed-weather feature
at a time in the combined hindcast. Neither method proves causality.
