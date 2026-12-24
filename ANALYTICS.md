# Analytics

PanelCut uses light, anonymous product analytics to check that features are working and to understand where the upload, extraction, review, and export flow can be improved. Events are sent to [PostHog](https://posthog.com). They are not used for advertising, and there are no accounts or person profiles.

Analytics is optional and off by default in self-hosted copies. It only runs when the operator configures a PostHog project key.

## What is tracked

Browser events cover the main flow:

- Opening the app, adding, rejecting, or removing files, and changing cutting options.
- Uploading: start, completion, failure, cancellation, resuming a job, and expired sessions.
- Reviewing: opening the review screen, switching filters, opening the panel editor, cropping, rotating, restoring, and deleting panels.
- Exporting: download clicked, completed, or failed.
- Feedback dialog: opened, submitted, or failed (category only, not the message text).

The server sends four job lifecycle events: `job_created`, `job_completed`, `job_failed`, and `job_cancelled`.

Events include only the properties needed to interpret them: counts, file sizes, page and panel counts, timings, error codes, selected cutting options, app version, anonymous random IDs stored in the browser, and standard browser/device metadata. URLs attached to browser events have `token`, `job`, and `internal` parameters redacted.

## What is not tracked

- File contents, uploaded PDFs or images, extracted panels, or previews.
- Filenames or display names.
- Job tokens, upload tokens, job IDs, or shareable job URLs.
- Feedback message text.
- Emails, names, or account details.
- Session recordings, replays, or snapshots. Session recording is disabled in the browser code, and no recorder script is loaded.
- Panel duplication and restore-all actions.
- Server-side export downloads.

## Privacy and opt-out

- Browsers sending Do Not Track or Global Privacy Control are not tracked.
- Local development is excluded, and the hosted deployment excludes the owner's own browsers.
- The app disables PostHog GeoIP enrichment. To avoid storing IP addresses at all, enable **Discard client IP data** in the PostHog project settings and leave session recording off.
- To disable analytics in a self-hosted copy, leave `PANELCUT_POSTHOG_KEY` unset or set `PANELCUT_ANALYTICS_DISABLED=1`. No extra Python packages are required for analytics.
