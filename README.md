# Comparative Evaluation of IaC and Ansible Pipelines

Research reproducibility repository for a controlled
comparative evaluation of Infrastructure as Code (IaC)
pipelines on Amazon Web Services (AWS).

## Experimental Design

The study compares three independent pipeline groups:

- Terraform + Ansible (TF)
- OpenTofu + Ansible (OT)
- AWS CloudFormation + Ansible (CF)

The final dataset contains 159 observations, comprising
53 observations per pipeline, executed in randomized order.

The five initial pilot observations per pipeline are
not included in the final experimental dataset.

## Evaluation Metrics

- Plan Time
- Apply Time
- Ansible Time
- Total Provisioning Time
- Destroy Time
- Deployment Success

All time measurements are expressed in seconds.

Plan Time is applicable only to Terraform and OpenTofu.

Total Provisioning Time is defined as Apply Time plus
Ansible Time. It excludes Plan Time, SSH waiting time,
HTTP verification, and Destroy Time.

Timing measurements use Python's monotonic performance
counter (time.perf_counter).

For CloudFormation, Apply Time includes stack creation
and its completion waiter. Destroy Time includes stack
deletion and its completion waiter.

## Dataset

The final experimental data are available in:

- results/randomized_schedule.csv
- results/main_experiment/metrics.csv
- results/main_experiment/environment_checks.csv
- results/main_experiment/run_progress.csv

Public IP addresses in environment_checks.csv have been
redacted for publication. The timing measurements and
statistical data are preserved.

The final dataset contains 159 completed observations.

## Repository Structure

- terraform-ansible/: Terraform configuration
- opentofu-ansible/: OpenTofu configuration
- cloudformation-ansible/: CloudFormation configuration
- ansible/: Configuration management playbook
- scripts/: Experimental automation
- analysis/: Statistical analysis and visualization
- results/: Final experimental datasets

## Statistical Reproducibility

The analysis was verified using Python 3.12.3 and the
dependencies listed in analysis/requirements.txt.

From the repository root, create a Python environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r analysis/requirements.txt
```

Run the statistical reproduction workflow:

```bash
python reproduce_analysis.py
```

The workflow regenerates descriptive statistics,
assumption tests, inferential tests, effect sizes,
post-hoc comparisons, and supporting summaries.

A clean-output reproduction test regenerated all ten
expected statistical output files, matching the
reference results.

This verification used the original analysis software
environment. Installation on a separate computer has
not been independently verified.

## Visualization

The visualization scripts use Times New Roman when
available and fall back to DejaVu Serif otherwise.

A custom font file may be specified using the
TA_FONT_PATH environment variable.

Font files are not distributed in this repository.

## Infrastructure Experiment Scripts

The infrastructure configurations and experimental
automation scripts are provided for methodological
transparency.

The original experiments used an offline provider
installation configuration for Terraform and OpenTofu.

Local provider mirrors and CLI configuration files
are not distributed. The publication copy supports
the existing/default CLI provider configuration when
the local offline configuration is unavailable.

This fallback has not been tested through a new
AWS deployment.

Before attempting a new infrastructure experiment,
review AWS credentials, SSH key references, AMI
availability, provider versions, network access,
workspace paths, and potential AWS charges.

The published dataset is a completed experiment.
Do not reset or overwrite it to run a new experiment.
Use a separate working copy and a separate output
dataset for new experiments.

The run-next.sh entry point requires explicit opt-in
for AWS execution. Other infrastructure scripts may
also execute AWS operations when explicitly invoked.

Statistical reproduction does not require AWS access.

## Reproducibility Scope

The statistical results have been reproduced from
the final dataset without rerunning AWS experiments.

The publication copy contains portability adjustments.
It is not a claim of independently verified end-to-end
infrastructure deployment on a new machine.

Credentials, private keys, Terraform state files,
saved plans, provider binaries, and private logs
are excluded from publication.
