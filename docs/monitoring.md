# 05 - Monitoring & Notifications

## 1. Notification Architecture

The design uses the native notification systems of Proxmox VE and PBS for email-based operational alerts. The reference implementation uses Cloudflare Email Service's authenticated SMTP relay; another compatible SMTP service may be substituted.

![Native notification architecture](diagrams/notification-architecture.svg)

Direct email delivery initially failed because SMTP connection attempts timed out. An authenticated Cloudflare SMTP Relay was configured instead. Native notification target tests from both Proxmox VE sources and PBS succeeded, with receipt confirmed at the destination. These were delivery tests, not evidence that every natural failure produces an email or an end-user push notification.

## 2. Monitoring Coverage

| Operation | Source |
| --- | --- |
| VM Backup | Proxmox VE |
| Container Backup | Proxmox VE |
| Scheduled Backup Jobs | Proxmox VE |
| Verification Jobs | PBS |
| Prune | PBS |
| Garbage Collection | PBS |

## 3. Native Notification Configuration

| Setting | Value |
| --- | --- |
| Notification System | Native |
| Delivery Method | SMTP |
| Relay | Cloudflare SMTP Relay |
| Authentication | Enabled |
| Warning | Enabled |
| Error | Enabled |
| Unknown | Enabled |

The reference configuration routes warning, error, and unknown outcomes to the configured email destination. Match PVE backup events and the intended PBS task types separately. The public design does not rely on email to trigger any backup, restore, or maintenance operation. A missing invocation or an unreachable sender may produce no usable alert; check expected task execution and snapshot freshness separately (see [troubleshooting](troubleshooting.md)).

## 4. Optional AI Integration

Where the feature and workspace policy allow it, ChatGPT Dot may receive notification emails for a task the owner has already configured or authorized. The owner can also forward notifications with instructions. Receiving mail from an infrastructure sender does not authorize a new task. Relay acceptance, mailbox receipt, AI processing, and end-user notification are separate events; test each intended stage. Do not assume automatic analysis or push delivery.

Availability depends on account and workspace settings. The current [OpenAI email guidance](https://help.openai.com/en/articles/20001732-set-up-and-use-your-dots-email) describes owner-authorized tasks and plan-specific handling of third-party email. In particular, Enterprise preview restrictions may prevent direct infrastructure-sender mail from reaching Dot; use an authorized owner-forwarded workflow when needed. Keep this integration optional.

Notifications can reveal hostnames, guest identifiers, errors and operational metadata even when backups remain local. Review recipients and provider policies, send only necessary data, and treat email content as untrusted input. Never transmit credentials, keys, or backup archives through this route. See [security](security.md).

![Optional AI email integration](diagrams/optional-ai-notifications.svg)

## 5. Deployment

Configure an authenticated SMTP target and notification matchers through the native Proxmox VE and PBS interfaces. For the Cloudflare reference relay, the documented submission endpoint is `smtp.mx.cloudflare.net`, port `465`, implicit TLS, username `api_token`, and a scoped Email Sending API token as the password. Use an onboarded authorized sender domain. Confirm account availability and current settings in the [Cloudflare SMTP documentation](https://developers.cloudflare.com/email-service/api/send-emails/smtp/). Store the token in native protected configuration. Specify the operator's mailbox or an eligible owner-configured Dot workflow.

Send a native notification target test from each source and confirm actual receipt at the intended destination. Native SMTP targets send through the relay rather than the system mail transfer agent. Unlike sendmail targets, they do not themselves retry failed delivery. Newer PVE and PBS versions may queue notification events before dispatch and retry an interrupted worker, but a failed delivery to an individual target is not automatically retried. Consult the installed-version behavior; do not rely on the notification queue for backup execution or guaranteed delivery. A message accepted by a local mail queue or relay is not proof of destination receipt. See the [PVE notification reference](https://github.com/proxmox/pve-docs/blob/master/notifications.adoc) and [PBS notification reference](https://pbs.proxmox.com/docs/notifications.html). For an optional Dot workflow, verify receipt, the owner-authorized analysis, and intended notification independently. No backup or recovery action depends on AI processing.
