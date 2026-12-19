# Guest feedback service

GitHub Pages serves the camera test. The write-only endpoint runs on [Sites](https://winnilab-feedback.ariel-smoliar.chatgpt.site). The owner can review the `feedback` table in the private `DB` binding through Sites. To disable collection, clear `FEEDBACK_API` in `site/build.py` and rebuild. The page then offers local notes and the public GitHub form. Never put credentials in the site build.

## Service contract

Use the Worker handler in `feedback.ts` for `/api/feedback` and bind its private D1 database as `DB`. Apply `schema.sql` once through the host migration process. Keep the same schema in local and deployed environments. Serve only POST and OPTIONS at this path. Do not expose a read route. The owner reviews reports through the host’s private database tools.

The browser sends JSON with a random retry ID, `camera`, the selected branch or `none`, and up to 1,000 characters of text. The server adds the creation time and stores no contact field. The origin check restricts ordinary browser submissions to the GitHub Pages origin. It cannot authenticate a tester. Treat all reports as untrusted. The shared limit of 120 accepted submissions per minute bounds writes and can affect legitimate submissions during bursts. Request bodies must be at most 8 KiB.

## Test and activate

With the Worker running locally on port 8793 against an isolated database, run `node site/feedback/check-feedback.mjs`. This writes a fictional test note. Confirm one row for the retried ID and that GET returns no reports. Check the published endpoint with a synthetic submission from the live Pages origin before enabling the form. Set `FEEDBACK_API` to the tested HTTPS endpoint, rebuild and run the browser suite. Confirm that a network failure retains the draft and that a retry does not store a second row. The remote store and local notes have separate lifecycles. Do not publish report contents.
