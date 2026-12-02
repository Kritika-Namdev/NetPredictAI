# Healthy forecast example

`healthy_examples_h3.csv` contains 100 held-out test rows which the current 3-row model classifies as `OK`, with a non-congested target at that forecast offset. It includes the preprocessed model features so the CSV prediction endpoint can reproduce those predictions exactly.

In the dashboard, open **Upload CSV**, select **3s**, and upload this file. The evaluator uses `target_h3` as the matching future label. This file is regenerated after retraining with:

```powershell
python src/create_healthy_demo.py
```

This is a demo sample, not a substitute for evaluating other telemetry.
