# LinkedIn MCP

A personal LinkedIn MCP server built with Python and FastMCP.

The first development target is local execution on WSL. Deployment to a VPS will be considered after local validation.

## Goals

- Read LinkedIn profile data exposed by the official LinkedIn APIs.
- Prepare profile improvements for manual review.
- Draft LinkedIn posts.
- Publish posts only after explicit human approval.
- Keep OAuth credentials and tokens out of source control.

## API limitations

LinkedIn API access depends on the products and permissions approved for the application. OpenID Connect profile scopes do not grant unrestricted access to edit profile sections such as the headline, About, experience, or skills. The server must expose only operations supported by the granted permissions.

## Development status

Initial project setup. OAuth integration and MCP tools are not implemented yet.

## Local development

The initial setup guide will be added with the application scaffold.

## Security

Never commit `.env`, OAuth client secrets, access tokens, refresh tokens, private keys, or database credentials.

All public post creation must require an explicit approval step.
