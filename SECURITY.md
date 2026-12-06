# Security Policy

## Supported scope

The project is currently a local-first, single-user development application. It is not approved for public or multi-user deployment.

Security reports are welcome for the current code in the default branch. The maintainer may not be able to provide a guaranteed response or remediation timeline.

## Reporting a vulnerability

Please do not report exploitable vulnerabilities in public GitHub issues or pull requests.

Use GitHub's private vulnerability reporting / **Report a vulnerability** feature for this repository if it is enabled. If private reporting is unavailable, contact the repository owner through their GitHub profile and request a private channel before sharing technical details.

Include, where possible:

- A concise description and impact.
- Affected commit, version, or file.
- Reproduction steps or a proof of concept that does not access another person's data.
- Any suggested mitigation.

Do not include real LinkedIn credentials, OAuth tokens, personal data, or other secrets in a report.

## Security design expectations

- Keep OAuth client secrets and tokens out of source control.
- Preserve OAuth state validation and token encryption.
- Never expose the local server publicly without authentication, TLS, durable state, rate limiting, secure secret management, backups, monitoring, and a security review.
- Keep publishing behind explicit approval of the exact post content.
- Use only LinkedIn's official APIs and permissions.
