# Troubleshooting

Work tier by tier: web, then API, then database, then AWS networking.
Start with the smoke test against the API:

```bash
python3 scripts/incident_checks.py smoke --base-url http://localhost:5000
```

## Web page loads but the incident list errors

The web tier is up but cannot reach the API.

- Confirm the API process is running and note the exact URL it listens on.
- Check `ApiBaseUrl` in the web tier configuration matches that URL,
  including scheme and port. The committed default is
  `https://localhost:7123`; a plain-HTTP local API run will not match it.
- If you changed the API port, update `ApiBaseUrl` rather than hard-coding
  URLs in controllers.

## Smoke test: connection refused

Nothing is listening at that address. Check the API actually started
(startup errors print before the listening message), the port in
`--base-url`, and any local firewall. On EC2, also check the app security
group allows the port from where you are testing.

## API exits at startup: "Database:Host is required" (or Username/Password)

No connection string and no `Database:*` settings were supplied. The API
fails fast by design. Provide `ConnectionStrings:CloudOpsTrackerDb` or the
`Database:Host/Name/Username/Password/Port` settings through environment
variables or user-secrets. Never commit real credentials to appsettings.

## API starts, then fails on the first request or during migration

The API applies its EF Core migration at startup, so database problems often
surface immediately:

- Can the API host resolve and reach the SQL Server host on port 1433?
  On AWS, the database security group should allow 1433 only from the app
  tier, and RDS sits in isolated subnets with no internet route.
- Are the credentials correct and does the login have rights to create or
  alter tables for the migration?
- TLS: the connection is built with encryption on and server-certificate
  validation enforced. A local SQL Server with a self-signed certificate
  will be rejected; use a properly configured local instance for dev.

## Creating an incident returns HTTP 400

Data-annotation validation failed: title is required (max 120 characters)
and description is capped at 1000. Priority and status are required fields
but the API does not restrict their values, so check payloads first with:

```bash
python3 scripts/incident_checks.py validate incident.json
python3 scripts/incident_checks.py validate incident.json --require-status
```

## Incident saved with a strange priority or status

That is the known gap above: direct API callers can store values the UI
never offers. Fix the record through the edit page, and validate payloads
with the script before submitting from scripts or other tools.

## Terraform plan wants to recreate the network

Check you are planning the intended environment and stack (`infra/platform`
composes network, database, and EC2 in one state per environment). Planning
the older standalone network stack against a platform-managed environment
will look like mass replacement. Never apply a plan you cannot explain;
lab environments are cheap to destroy and rebuild, production data is not.

## GitHub Actions cannot assume the AWS role

Authentication is OIDC based. Confirm the workflow runs from the branch and
environment the bootstrap stack trusted, and that `AWS_ROLE_ARN` in the
GitHub Environment matches that environment's role. There are no stored AWS
access keys to rotate.
