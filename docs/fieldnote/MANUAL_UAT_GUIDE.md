# FieldNote manual acceptance

Use a private test workspace. Keep the recorded questions and source links with the test result. The test owner can mark each row Pass, Fail, or Blocked after trying it.

## Start locally

1. Configure the approved model provider and verify that the selected model appears in FieldNote Settings. For the current FieldNote acceptance runs, use the configured Google/Gemini provider; do not change the user's saved provider or credentials as part of testing. Configure search separately and note whether it is keyless or uses Tavily.
2. Start the backend and frontend in separate terminals using the README. In the backend terminal, the app target is `app.main:app`. Open the local frontend and check that the sidebar indicates API connectivity.
3. If you are using an invited workspace instead, enter the workspace name and the access key from the operator. Sign out at the end. Keep the access key out of screenshots and this record.

## Research

| Test | Steps and expected behavior | Your result |
| --- | --- | --- |
| Technical and deeper source | Ask: “How do Python `asyncio.create_task` and `asyncio.to_thread` propagate context variables? Do changes made to a context variable in a worker thread copy back to the calling async task? Discuss each API separately.” In Activity, find a source the run followed from another retrieved page. Open the parent and child links, then verify the cited passage changes or qualifies the answer. | |
| Comparison | Ask when a small team should use SQLite or PostgreSQL. Request the same criteria for both, including concurrent writes and operational overhead. Compare the sources, inspect disagreements, and confirm each conclusion has appropriate evidence. | |
| PDF | Ask what Guideline 9 says about device independence in the [original WCAG 1.0 PDF](https://www.w3.org/TR/WAI-WEBCONTENT/wai-pageauth.pdf). Check the cited text and physical page locator in the document. | |
| Partial and offline | Include a public source you are authorized to test that the app cannot retrieve. The app should explain the limitation and keep useful evidence from other sources. Stop a test model service and confirm that the app reports the failure clearly. | |
| Exact subject | In one new conversation, ask “Infinix GT 30 Pro specifications.” Follow with “How much watt charging does it support?” Find the linked run in Investigations, then open Activity and inspect the search queries and passages. Verify the target stays GT 30 Pro throughout. Try “Now tell me about GT 20 Pro.” and check the next search. | |
| Ambiguity and restart | Discuss two devices, then ask an ambiguous question with “it.” Expect a clarification. In a single-subject conversation, restart FastAPI before asking a follow-up and check that the exact subject is retained. | |

## Workspace and recovery

| Test | Steps and expected behavior | Your result |
| --- | --- | --- |
| Conversation memory | Continue an older conversation. Open Memory, preview context for a draft, correct the summary, and reopen the workspace. The correction should persist. Rebuild and delete the summary. Turn off saved context for a new question and inspect the context used in its reply. | |
| Projects | Create two projects. Add instructions, a note, a pinned source, a saved finding, and a memory in the first. Start a scoped question and inspect its context. Repeat with memory disabled and in a separate global conversation. Only the first enabled scoped question should use the saved project memory. | |
| Evidence and analysis | Inspect evidence and exact passages. Create a comparison or report. Reopen it, replay it, and inspect the artifact links and source provenance. Try to open a project record from a different project scope. | |
| Workflows | Start a simple workflow and one with multiple bounded tasks and dependencies. Inspect child job, source, and citation records. Pause, resume, and cancel a test run. Check errors and partial child work remain visible. | |
| Monitoring | Create a source monitor after opting in. Open the first baseline. With an operator-controlled public test source, change a meaningful passage and let the next check run. Check the before and after excerpts, citation links, and alert read state. Pause, restart FastAPI, resume, and verify the catch-up shows once. | |
| Data lifecycle | Archive and restore a test conversation or investigation. Verify a deleted test record leaves the workspace list. Ask the operator to export and restore a test workspace and inspect the recovered citations. | |

## Layout and shared access

1. Try full-size and narrow browser windows. Use the keyboard to switch workspaces, open and close settings, select monitoring fields, and inspect sources. Check focus is visible and content remains usable at 200% zoom.
2. In a shared test installation, sign in as two different invited users in separate browser profiles. Create a temporary record in one and try to open its URL or ID in the other. The other user should never see it. Ask the operator to verify HTTPS, CORS, rate limits, and recovery against the deployed endpoints.
3. Record slow responses, browser errors, incorrect citations, and any cases where the app calls incomplete evidence a complete answer.

| Date | Commit or build | Tester | Browser and device | Outcome | Evidence or issue ID |
| --- | --- | --- | --- | --- | --- |
| | | | | | |
