# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 1.0.x   | Yes       |

## Reporting a vulnerability

IoT Simulator is a **local developer tool**. Even so, please report security issues privately rather than opening a public issue.

1. Email the maintainer via the address listed on the GitHub profile for [lmjvdl](https://github.com/lmjvdl), **or**
2. Use GitHub **Private vulnerability reporting** on the repository (Security → Report a vulnerability) if enabled

Please include:

- A clear description of the issue
- Steps to reproduce
- Affected version / commit
- Impact assessment if known

You should receive an acknowledgement within a reasonable time. Please give maintainers a chance to fix and release before public disclosure.

## Scope notes

- The app is intended to bind to loopback in desktop mode
- Do not expose development `runserver` to untrusted networks
- WebSocket targets and payloads are controlled by the local user; treat them as trusted local configuration
