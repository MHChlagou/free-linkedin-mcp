# Roadmap

This roadmap separates the completed local implementation from the remaining work required to validate and safely operate the LinkedIn integration.

## Status

- [x] Core MCP server and local WSL development setup
- [x] LinkedIn OAuth 2.0 authorization-code flow and state validation
- [x] Encrypted local token storage
- [x] OIDC profile lookup
- [x] Persistent SQLite post drafts and explicit approval workflow
- [x] LinkedIn Posts API publishing integration
- [x] Draft editing, discarding, rejection, scheduling and failure tracking
- [x] Link, image and document posts, visibility choice, post deletion, comments and reactions (not yet validated against the live API)
- [x] Connection status and disconnect tools, MCP resources and prompt
- [x] Automated hygiene checks, linting, and unit tests
- [x] CI passed for the merged implementation

## Next steps

### 1. Configure the LinkedIn Developer application
- [ ] Create or select the LinkedIn Developer application.
- [ ] Add the exact local redirect URL: `http://localhost:8000/oauth/linkedin/callback`.
- [ ] Configure `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`, `LINKEDIN_REDIRECT_URI`, `LINKEDIN_SCOPES`, and `LINKEDIN_API_VERSION` in the local, untracked `.env` file.
- [ ] Request/enable the required products and permissions, including `w_member_social` for member post creation.
- [ ] Confirm the configured Posts API version is currently supported by LinkedIn.
- [ ] Keep all credentials out of Git; never add real secrets to `.env.example` or commit history.

**Acceptance:** the app starts locally, OAuth completes successfully, and the authorized member profile can be read.

### 2. Validate the end-to-end publishing flow
- [ ] Run the server on WSL and verify the health endpoint and MCP endpoint.
- [ ] Complete OAuth and verify that the token file is encrypted and stored locally.
- [ ] Exercise draft creation, retrieval, pending-review listing, and approval.
- [ ] Publish one clearly identified test post only after reviewing and explicitly approving its exact text.
- [ ] Verify the created post on LinkedIn and record the returned post identifier.
- [ ] Confirm that text with reserved characters such as parentheses and hashtags is shown as written.
- [ ] Validate a link post, an image post, a document post and a connections-only post.
- [ ] Validate scheduling, deletion of the test post, and comments and reactions if `w_member_social_feed` is granted.
- [ ] Test expired/revoked-token and insufficient-permission behavior; document the required reconnect procedure.

**Acceptance:** a test post is created through the official LinkedIn API only after explicit approval, and expected error paths are understandable.

### 3. Improve operational resilience
- [ ] Decide whether refresh-token support is available for the approved LinkedIn product and implement it only in accordance with LinkedIn's current documentation.
- [ ] Replace in-memory OAuth state storage before supporting multiple workers or restarts.
- [ ] Define encrypted token backup and recovery procedures.
- [ ] Add structured, secret-safe logging and operational health checks.
- [ ] Review SQLite backup, concurrency, and retention requirements.

**Acceptance:** token lifecycle, restart behavior, recovery, and operational failures have documented and tested handling.

### 4. Prepare for remote deployment (do not expose the current local server)
- [ ] Design authenticated MCP client access and authorization.
- [ ] Enforce TLS, secure cookie settings, trusted-host/origin controls, and rate limiting.
- [ ] Move secrets to a managed secret store and define key rotation.
- [ ] Select durable storage for OAuth state and drafts if deploying more than one instance.
- [ ] Add monitoring, alerting, backups, dependency updates, and a deployment/rollback procedure.
- [ ] Perform a security review before opening network access.

**Acceptance:** a documented threat model and deployment checklist are reviewed and all mandatory controls are implemented before public or network exposure.

### 5. Optional product extensions
- [ ] Reassess profile-editing capabilities only if LinkedIn grants the necessary official API permissions.
- [ ] Consider video, multi-image and poll posts, and link thumbnails, after the current formats are validated.
- [ ] Add integration tests using mocked LinkedIn responses; keep live API tests opt-in and credential-gated.

## Release gate

The project is considered locally integration-validated after steps 1 and 2 pass. It is not production-ready or safe for public exposure until step 4 is completed and reviewed.
