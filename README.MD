# AWS for Data Engineering — Hands-On Learning

A record of everything I built while learning AWS from a Data Engineering perspective.
Every service here was set up end to end in my own AWS account — not just read about.

---

## What's in this repo

| File | What it does |
|---|---|
| `s3.py` | Connects to S3 from local Python using boto3 and lists all buckets in the account |
| `aryalambda.py` | Lambda function — moves a file from one S3 folder to another and deletes the original |
| `trigger.py` | Lambda function — triggers an AWS Glue ETL job programmatically |
| `.env.example` | Template for the credentials the scripts expect (real `.env` is gitignored) |

---

## Setup

```bash
# clone and enter the repo
git clone <your-repo-url>
cd aws

# create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

# install dependencies
pip install boto3 python-dotenv
```

Create a `.env` file in the project root (see `.env.example`):

```
aws_access_key_id=YOUR_KEY
aws_secret_access_key=YOUR_SECRET
aws_region=ap-south-1
```

Then run:

```bash
python s3.py
```

> The `.env` file is listed in `.gitignore` and must never be committed.

---

## Foundations

**Cloud computing** — renting computing resources (servers, storage, databases) over the
internet on a pay-as-you-go basis, instead of buying and maintaining your own hardware.

A good way to picture it: Flipkart's Big Billion Days. Roughly 10 lakh users on a normal
day, 10 crore during the sale. Buying hardware for peak load means ~360 days of idle
servers a year. On cloud, you scale up for the sale week and scale back down after.

**The three service models** differ only in how much you manage versus how much the
provider manages:

| | You manage | Provider manages | Example |
|---|---|---|---|
| **IaaS** | OS, runtime, app, data | Hardware, virtualization, network | EC2 |
| **PaaS** | App, data | Everything below it | RDS |
| **SaaS** | Nothing — you just use it | Everything | Gmail, Salesforce |

---

## Services I worked with

### 1. IAM — Identity and Access Management

Everything in AWS sits on top of IAM. Nothing talks to anything without permission.

- **User** — who you are
- **Policy** — what you're allowed to do (AWS-managed or custom)
- **Group** — shared permissions for a set of users
- **Role** — temporary credentials, used by *services* rather than people

**Built:** an admin IAM user for daily use instead of the root account, user groups, and a
role (`glueAccessS3`) that lets AWS Glue read from my S3 bucket.

**Key takeaway:** services never get access keys — they assume roles. The credentials are
temporary, rotated by AWS, and never stored in code. When a Lambda function needs S3, you
attach a role to the function; you don't hardcode a key.

### 2. Virtualization and EC2

Virtualization splits one powerful physical server into multiple isolated virtual machines,
each with its own OS. The software layer that does this is the **hypervisor**.

Physical server = an apartment building. Each VM = an individual flat.

**EC2** (Elastic Compute Cloud) is the service that rents those VMs out.

**Built:** launched a t3.micro Linux instance in the Mumbai region, configured a key pair
and security group, connected over SSH, and terminated it afterwards.

**Key takeaway:** terminate, don't just stop — a stopped instance still holds attached
storage. Also, security groups should allow SSH from your own IP, not from `0.0.0.0/0`.

### 3. S3 — Simple Storage Service

Object storage. This is the foundation of a data lake, **not** a data warehouse — there's
no schema and no query engine, just objects sitting in buckets. Schema comes later, at read
time, through a catalog.

**Built:** a bucket with `raw/` and `processed/` prefixes, the standard layered layout for
a data lake.

**Key takeaway:** bucket names are globally unique across every AWS account on the planet —
my first choice was already taken. Block Public Access stays on by default, and for good
reason: most famous cloud data leaks have been misconfigured public buckets.

### 4. Accessing S3 with the SDK (boto3)

**Built:** a Python script that authenticates with an IAM user's access keys and lists every
bucket in the account, with credentials loaded from a `.env` file rather than hardcoded.

**Key takeaway:** the console, the CLI, and the SDK are all wrappers over the same REST API.
Once you understand the response shape — a dict containing a list of dicts — most boto3
calls start to look the same:

```python
response = s3_client.list_buckets()
for bucket in response['Buckets']:
    print(bucket['Name'])
```

`list_objects_v2` follows the identical pattern; only the keys change.

### 5. Lambda — serverless compute

Run code without provisioning servers. Scales automatically, runs on a trigger, and you pay
only for execution time. Best suited to short tasks (there's a 15-minute cap per invocation).

**Built:** a function triggered by an S3 upload — when a file lands in the `trigger/` folder,
it's copied to a destination folder and the original is deleted. Execution logs go to
CloudWatch.

**Key takeaway:** inside Lambda you don't pass any keys to boto3. The function inherits
permissions from its execution role, so `boto3.client('s3')` just works.

### 6. Glue — serverless data integration

**Data Catalog** — the metadata layer. Databases and tables that describe where data lives
and what shape it's in.

**Crawlers** — scan a path in S3, infer the schema, and register tables in the catalog
automatically.

**Built:** a crawler (`democrawler`) that scanned my `raw/` prefix and created a table in
a database called `demodb` without me writing any DDL. Then a Visual ETL job
(`demopipeline`) that reads the raw CSV, drops a column, and writes the result back to
`processed/` as a **Delta table**. Finally, a Lambda function that triggers that job with
`start_job_run`.

**Key takeaway:** a Glue **job** and a Glue **workflow** are different things — a workflow
orchestrates multiple jobs and crawlers. Calling `start_workflow_run` on a job name throws
`EntityNotFoundException`. Also worth knowing: Glue is not in the free tier and bills per
DPU-hour, so every run costs money.

### 7. Athena — serverless SQL on S3

Athena puts an abstraction layer over files in S3 so you can query them with plain SQL —
no servers, no loading step.

**Built:** queried the crawler-registered table directly, with query results written to their
own S3 prefix.

**Key takeaway:** Athena shares the same Glue Data Catalog, so anything a crawler registers
is immediately queryable. It bills per **TB scanned**, which is exactly why columnar formats
like Parquet and Delta matter — a query reads only the columns it needs instead of the whole
file.

---

## The pipeline, end to end

```
CSV file
   │
   ▼
S3 (raw/) ──── Crawler ───▶ Glue Data Catalog ───▶ Athena (SQL queries)
   │                                │
   │                                │
   ▼                                ▼
Lambda (trigger) ─────────▶ Glue ETL job
                                    │
                                    ▼
                            S3 (processed/) — Delta format
```

---

## Things that broke, and what they taught me

- **`ModuleNotFoundError: No module named 'boto3'`** — the package was installed in one
  Python environment and the script was running in another. `pip install` and `python` have
  to happen in the same activated venv.
- **Glue Data Preview failing with a null error** — the error carried an empty request ID and
  status code, meaning the request never reached AWS at all. It was a console-side bug, not a
  problem with my job: the job itself ran fine and wrote its output. Reading *where* an error
  comes from is half of debugging it.
- **`start_workflow_run` vs `start_job_run`** — named concepts in AWS are precise. A job is
  not a workflow.

---

## Next

- Orchestration with Airflow
- Transformations with dbt
- A full end-to-end pipeline project

---

*Built as part of my transition into Data Engineering.*