# results/

Empty on purpose. These files appear only after you run the scripts on real data:

| File | Created by |
|---|---|
| classifier_cv_results.csv, classifier_test_report.txt, confusion_matrix.png, fyp_domain_predictions.csv | scripts/train_domain_classifier.py |
| eval_runs.csv, labelling_sheet_labeller1.csv, labelling_sheet_labeller2.csv | scripts/make_labelling_sheet.py |
| eval_summary.csv, eval_per_query.csv | scripts/compute_metrics.py |
| eval_comparison.png | notebooks/03_embedding_evaluation.ipynb |

Never type numbers into these files by hand - every reported metric must come from a real run.
