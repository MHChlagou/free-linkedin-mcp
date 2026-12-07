# Roadmap

This roadmap separates the completed and released local implementation from the remaining work required to finish validating and to safely operate the LinkedIn integration.

## Status

- [x] Core MCP server and local WSL development setup
- [x] LinkedIn OAuth 2.0 authorization-code flow and state validation
- [x] Encrypted local token storage
- [x] OIDC profile lookup
- [x] Persistent SQLite post drafts and explicit approval workflow
- [x] LinkedIn Posts API publishing integration
- [x] Draft editing, discarding, rejection, scheduling and failure tracking
- [x] Link, image and document posts, visibility choice and post deletion, validated against the live API
- [x] Comment and reaction tools (not yet validated against the live API: they need `w_member_social_feed`)
- [x] Connection status and disconnect tools, MCP resources and prompt
- [x] Automated hygiene checks, linting, and unit tests
- [x] CI passed for the merged implementation
- [x] Release 0.3.0: package on PyPI, tagged GitHub Release with checksums, and public image on GHCR

## Next steps

### 1. Configure the LinkedIn Developer application
- [x] Create or select the LinkedIn Developer application.
- [x] Add the exact local redirect URL: `http://localhost:8000/oauth/linkedin/callback`.
- [x] Configure `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`, `LINKEDIN_REDIRECT_URI`, `LINKEDIN_SCOPES`, and `LINKEDIN_API_VERSION` in the local, untracked `.env` file.
- [x] Request/enable the required products and permissions, including `w_member_social` for member post creation.
- [x] Confirm the configured Posts API version is currently supported by LinkedIn.

Standing rule: keep all credentials out of Git; never add real secrets to `.env.example` or commit history.

**Acceptance:** the app starts locally, OAuth completes successfully, and the authorized member profile can be read. Met.

### 2. Validate the end-to-end publishing flow
The checked items were run on 2026-12-07 against the code released as 0.3.0, using connections-only test posts that were deleted afterwards.

- [x] Run the server on WSL and verify the health endpoint and MCP endpoint.
- [x] Complete OAuth and verify that the token file is encrypted and stored locally.
- [x] Exercise draft creation, retrieval, pending-review listing, and approval.
- [x] Publish one clearly identified test post only after reviewing and explicitly approving its exact text.
- [ ] Verify the created post on LinkedIn. LinkedIn returned a post identifier for each test post, but nobody looked at the posts before they were deleted.
- [ ] Confirm that text with reserved characters such as parentheses and hashtags is shown as written. LinkedIn accepted the escaped text; how it is displayed has not been checked.
- [x] Validate a link post, an image post, a document post and a connections-only post.
- [x] Validate scheduling and deletion of the test post.
- [ ] Validate a post with `PUBLIC` visibility, with and without an attachment.
- [ ] Validate comments and reactions. LinkedIn refused both because the token had no `w_member_social_feed`, which LinkedIn lists for the Community Management API.
- [ ] Test expired/revoked-token behavior and document the required reconnect procedure. Insufficient permission was exercised: the refused comment and reaction returned a message naming the missing permission.

**Acceptance:** a test post is created through the official LinkedIn API only after explicit approval, and expected error paths are understandable. Met for connections-only posts.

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
- [x] Reassess profile-editing capabilities. LinkedIn's Profile Edit API requires `w_compliance`, a private permission granted to select developers, so profile editing stays out of scope.
- [ ] Consider video, multi-image and poll posts, and link thumbnails.
- [x] Add integration tests using mocked LinkedIn responses. Live API tests stay manual and credential-gated.

## Release gate

The project is considered locally integration-validated after steps 1 and 2 pass. Step 1 has passed, and step 2 has passed except for its open items. It is not production-ready or safe for public exposure until step 4 is completed and reviewed.
