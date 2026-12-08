# USDA Professor Check-in — App Demonstration

## Scope and status
This package is a deployable **check-in candidate**, not a validated final deliverable. The script syntax and data contracts have been checked; the Streamlit interface and remote AI service have **not** been tested in this offline environment.

## Suggested 5-minute walkthrough
1. **Executive overview (45 seconds):** Show six-page engagement comparison and device distributions. Explain that source export summaries and detailed-record analyses are separate.
2. **Exploratory deep dive (45 seconds):** Show country concentrations, month-number comparisons, and cross-device engagement. Explain the year limitation and the need for a separate GSA agency-level export.
3. **Traffic quality (60 seconds):** Explain the reproducible high-suspicion heuristic: top 1% of sessions per page/device, duration <=10 seconds, bounce >=75%. Show all versus screened sensitivity estimates. Emphasize that records are not confirmed bots.
4. **Predictive drivers (60 seconds):** Identify engaged sessions/total sessions as the target and page/device/geographic bucket/month as predictors. Show held-out validation and permutation importance. Acknowledge remaining error and the nonchronological holdout.
5. **Profiles & friction (45 seconds):** Select Radio / desktop and then Grants and loans / mobile. Explain that page/device traffic segments are proxies, not individual personas or observed task success. Recommendations are testable design hypotheses.
6. **Strategic AI assistant (45 seconds):** If configured, ask: 'Which page/device group should USDA investigate first, and what evidence supports that priority?' Then ask 'Can we conclude that these are verified bots?' If the API key is absent, demonstrate the grounded data panels and clearly explain the pending live connection.

## Midterm feedback implementation
- *EDA evidence:* Additional country, month, page and device plots in the Deep Dive tab.
- *Bot approach:* Three-part transparent rule, record-level audit table and sensitivity comparisons.
- *Predictive modeling:* Target, predictor ranking, holdout metrics and caveats available in Predictive Drivers.
- *Visual layout:* Organized interactive plots, tabs, and decision-oriented summaries rather than text-heavy slides.
- *References:* The final booklet/deck will use APA citations; the application labels data provenance and limitations. APA citations for external methodology have not yet been fully integrated into the app.
- *Milestones:* Check-in candidate assembled; deployment and AI live test remain; system-wide GSA export and data audit are unresolved.

## Questions to raise with professor
- Are transparent **suspected automated traffic** flags and before/after sensitivity analyses acceptable without IP/user-agent ground truth?
- Are aggregate **page/device profiles** acceptable given the lack of individual-level session records?
- Is an engagement-proxy friction map acceptable if we label recommendations as usability-test hypotheses?
- Can we present the unresolved Radio summary/detail mismatch as a formal source limitation, or is a corrected export available?
- Can the agency-wide GSA dashboard export be submitted separately from the 6-page dataset?

## To deploy
1. Put **all contents** of this folder in a GitHub repository. Keep the `data/` folder intact.
2. Visit https://share.streamlit.io/ and choose your GitHub repository. Set `app.py` as the entrypoint. The `requirements.txt` file installs dependencies.
3. For the AI assistant, configure `OPENAI_API_KEY` in the app's **Streamlit Secrets settings**, never in the GitHub repository. Optionally configure `OPENAI_MODEL`.
4. Open the deployed app and test every tab, an AI response, the download button, and the GSA link before the check-in.

## Known blockers
- No live URL was produced in this build.
- The Streamlit runtime could not be installed in this offline environment, so code was checked statically rather than through a web-browser smoke test.
- AI assistant is not usable without a working API key, API access, and supported model.
- System-wide USDA timeseries is still separate and not bundled; this app links to the authoritative GSA dashboard.
