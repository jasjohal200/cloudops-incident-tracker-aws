# CloudOps Incident Tracker (AWS)

> **Project contributors:** Jas Johal (@jasjohal200) and Earlier Contributor (@earlier-contributor). **Original repository:** [earlier-contributor/CloudOpsTracker-AWS-3Tier](https://github.com/earlier-contributor/CloudOpsTracker-AWS-3Tier).

An incident-tracking application for cloud operations teams, built as a
three-tier system on AWS: a web front end, a REST API, and a SQL Server
database, with the infrastructure defined in Terraform.

- **Web tier** - ASP.NET Core MVC (`CloudOpsTracker.Web`) for listing,
  creating, editing, and deleting incidents in the browser.
- **API tier** - ASP.NET Core Web API (`CloudOpsTracker.API`, .NET 8) with
  `GET/POST/PUT/DELETE /api/incidents` and a `GET /healthz` health endpoint.
  Data access is Entity Framework Core with a checked-in migration.
- **Data tier** - Amazon RDS for SQL Server in isolated database subnets,
  provisioned by Terraform. The API reads its connection settings from
  configuration, so no credentials live in the repo.

## Architecture

```text
Browser -> Web (MVC) -> API (/api/incidents) -> EF Core -> RDS SQL Server
                              |
AWS (Terraform, infra/):      +-- EC2 app instance (SSM + CloudWatch agent
VPC, 2 AZs                        IAM role, database secret access)
  public subnets      (ALB security group defined; ALB itself is a later phase)
  private app subnets (EC2)
  isolated DB subnets (RDS, no internet route)
  NAT gateway for private-subnet egress (one in dev/stage/uat to control
  lab cost, one per AZ in prod)
```

Terraform is split into a one-time `infra/bootstrap` stack (state bucket and
GitHub OIDC roles), reusable modules (`network`, `database`, `ec2`), and a
composed `infra/platform` stack per environment (dev, stage, uat, prod),
each with its own state file and tfvars. GitHub Actions runs plan-only
checks on merge; applying infrastructure is a manual, environment-gated
step, and short-lived lab environments are destroyed after testing to
control cost. See [NETWORKING-SETUP.md](NETWORKING-SETUP.md) and
[PLATFORM-SETUP.md](PLATFORM-SETUP.md) for the original setup notes.

Honest scope: this is a training project. The network, database, and single
EC2 app tier exist in Terraform; ALB, Auto Scaling, and full observability
were planned later phases and are not in this repo. The API applies its EF
Core migration at startup, which the code itself notes would be a separate
controlled job in a larger production system.

## Run it locally

Requirements: .NET 8 SDK and a SQL Server instance the API can reach
(local, container, or RDS). The API fails fast at startup if database
configuration is missing.

```bash
# 1. Configure the API database connection (choose one style):
#    ConnectionStrings:CloudOpsTrackerDb, or Database:Host / Name /
#    Username / Password / Port. Use user-secrets or environment
#    variables, never committed appsettings.
# 2. Start the API, then the web tier:
dotnet run --project CloudOpsTracker.API
dotnet run --project CloudOpsTracker.Web
```

The web tier calls the API at `ApiBaseUrl` in its configuration
(default `https://localhost:7123`); update it if your API listens elsewhere.
In Visual Studio, `CloudOpsTracker.slnLaunch` starts both projects together.

Verify a running API with the support tooling added in this adaptation
(Python standard library only, no installs):

```bash
python3 scripts/incident_checks.py smoke --base-url http://localhost:5000
python3 scripts/incident_checks.py validate incident.json
```

`validate` checks a payload before you submit it: title required and at most
120 characters, description at most 1000, and priority/status limited to the
values the web UI offers (Low/Medium/High/Critical;
Open/In Progress/Resolved/Closed). The API enforces presence and length but
not the priority/status value sets, so this catches bad values before they
become messy incident data. Add `--require-status` for update payloads.

## Tests and validation

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Honest limits of this adaptation pass: the machine used here has Python 3.12
but no .NET SDK, Terraform, or AWS access. The new Python tests (12) were
run here and pass. The .NET build, Terraform validation, and any AWS
deployment were not re-verified in this pass; Terraform checks run in the
`network-ci` and `platform-ci` workflows, and the new `ci.yml` runs the
Python tooling tests.

## Skills demonstrated

Relevant to application support, production support, cloud support, IT
operations, and junior DevOps roles:

- Supporting a three-tier app end to end: browser, web tier, API, database,
  and knowing which tier to check first when something breaks.
- Health checks and smoke tests as a first triage step, plus payload
  validation to keep incident data clean.
- AWS networking basics: VPC design across two AZs, public/private/isolated
  subnets, NAT, route tables, and tiered security groups.
- Infrastructure as code with environments: reusable Terraform modules,
  per-environment state, plan-only CI, manual gated applies, and cost-aware
  teardown of lab environments.
- Identity and secrets hygiene: GitHub OIDC roles instead of stored AWS
  keys, EC2 instance profile with SSM and CloudWatch access, database
  credentials supplied by configuration.

## Repository map

- `CloudOpsTracker.API/` - REST API, EF Core data layer, migration.
- `CloudOpsTracker.Web/` - MVC front end calling the API.
- `scripts/incident_checks.py` - payload validator and API smoke test
  (added in this adaptation), with tests in `tests/`.
- `infra/bootstrap/`, `infra/modules/`, `infra/platform/`,
  `infra/environments/` - Terraform stacks, modules, and per-env variables.
- `.github/workflows/` - bootstrap, network, and platform pipelines, plus
  the Python tooling CI.
- `docs/TROUBLESHOOTING.md` - first checks for common failures.

## Before any deployment

Deployment identity in this copy is placeholder configuration: the GitHub
repository and OIDC subject segment in `infra/project.env` (including
`<GITHUB_OWNER_ID>` / `<GITHUB_REPO_ID>`), the `application_repo_url` values
in `infra/environments/*/platform.tfvars`, owner tags, and resource name
prefixes must be set to your own account, repository, and prefixes before
running any Terraform apply or OIDC workflow. Do not deploy it as-is.

## Troubleshooting

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Repository notes

This copy preserves earlier commit history untouched. Changes in this
portfolio copy, as new commits on top:

- This README (the original was empty), written for a support and junior DevOps
  audience, with honest notes on scope and on what was verified locally.
- `scripts/incident_checks.py` (payload validation and API smoke test)
  with unit tests, and a CI workflow for the Python tooling.
- `docs/TROUBLESHOOTING.md`.
- `NEXT-STEPS.md`, the one-time bootstrap checklist that had already been
  completed, is removed. It remains in earlier commits and in the original repo.

No AWS infrastructure was deployed from this copy.
