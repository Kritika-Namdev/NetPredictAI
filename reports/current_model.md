# Current Congestion Detector

This is the dashboard's default model. It classifies the congestion label on the same telemetry row; it does not claim a future-time forecast.

Validation recall target: 0.90. Operating threshold: 0.994535.
Chronological test: precision 0.9962, recall 0.9076, F1 0.9498, ROC-AUC 0.9998; TN=5112, FP=3, FN=80, TP=786.
Unseen-run holdout: precision 0.9977, recall 0.9161, F1 0.9552, ROC-AUC 0.9998; TN=8592, FP=3, FN=117, TP=1278.

The source timestamps have minute precision and repeat across multiple records. The existing row-offset targets are not valid seconds-ahead forecasts; see reports/results.md for the experimental future-row results and their limitations.