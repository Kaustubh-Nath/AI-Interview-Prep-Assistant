# Phase 8 frontend design and integration

## Stitch handoff

The source export contains 18 static HTML and PNG screen pairs and two theme design files. The HTML includes CDN Tailwind and Google Fonts, Material Symbols, remote image references, placeholder links and synthetic sample data. The light and dark variants share layouts. The interactive practice preview also includes visual-only animation. Registration, a working manual profile editor, configuration forms, pending operations and empty/error states required implementation. The original `stitch-export/` stays intact.

The React application uses the supplied mint and forest colors, terracotta emphasis, Manrope display type, DM Sans body type and IBM Plex Sans metrics. It retains the editorial landing hierarchy, top navigation, raised panels, dashboard summary cards and responsive stacked layouts. The landing photo comes from the supplied export and is served locally. Lucide provides consistent icons including the brand mark where the exported logo was unavailable. Mockup claims about hiring outcomes, scheduling, and telemetry were omitted. Practice and Mock Interview have separate native flows derived from the corresponding Stitch views.

## Screen-to-API mapping

| Source screen or family | React screen | FastAPI operations under /api/v1 |
|---|---|---|
| Landing and sign-in | Home, sign-in, and account registration | POST auth/register, POST auth/login, GET auth/me |
| Candidate dashboard | Overview | GET profile, paginated history, and history detail for learning priorities |
| Candidate profile and account settings | Candidate profile, catalogue, account settings | GET/PUT/DELETE profile, GET skills/categories/suggestions, GET/PUT preferences, GET account/export, DELETE account, POST auth/logout |
| Resume Matcher mockup | Job Intelligence, using a text job description | GET jobs and job detail, POST jobs/analyze and compatibility, DELETE job |
| Practice Studio light, dark and interactive export | Practice setup, active practice, completion | POST practice session, GET session, PATCH draft, POST answer/skip/reveal/regenerate/retry/withdraw/finalize, DELETE active draft |
| Live mock interview mockup | Mock setup, Coaching, Simulation, completion | POST mock session, GET session/results, POST answer/skip/pause/resume/end/next/retry/withdraw |
| Results diagnostic analytics | Analytics and assessment details | GET analytics/trends and compare, GET history detail for coverage, readiness, categories, topics, skills, difficulty, dimensions and findings |
| History and roadmaps | History, downloads, and roadmap plans | GET paginated history and detail, DELETE individual or confirmed bulk history, GET reports JSON/PDF, GET/POST/PATCH/DELETE roadmaps |
| Questions Library light and dark | Role-based generation in Practice Studio | The API has no independent curated question library |

Live speech telemetry, video, calendar bookings, a standalone question bank, and enterprise SSO have no corresponding development API. The web client exposes the implemented text-based workflows. Local appearance follows the selected theme or system preference and is stored only in the browser.

## Component and state flow

```mermaid
flowchart LR
    Browser --> App[React Router and shared shell]
    App --> Guard[Session identity guard]
    Guard --> Features[Workspace views]
    Features --> Query[TanStack Query and mutations]
    Query --> Client[Typed HTTP client]
    Client --> FastAPI[/api/v1]
    FastAPI --> Data[(SQLite in local development)]
    FastAPI --> AI[Centralized Groq service]
```

The client sends cookies with requests and supplies the API's CSRF header for mutations. A 401 from an owned resource clears cache and recovery references and redirects to sign-in. A rejected deletion password is checked against current identity so a bad password can be corrected without forcing logout. The client shares loading, empty/error, confirmation and form controls. Data views use query cache and invalidate affected collections after mutations. Recharts loads on the analytics route as a separate bundle. Dashboard trends and assessments come from backend data. Null scores remain unavailable.

Active interviews use the server's revision, operation identifier, permitted status and timer. Only an opaque session ID per workspace is stored in browser session storage and cleared when changing identity. Committed practice drafts are restored by the backend. Unsaved answer navigation gets a warning on workspace links or a page unload. The UI refetches after conflicts, never automatically repeats state-changing AI operations, and delegates adaptive decisions to the server. The small additive `position` response field identifies the current Practice turn even when unvisited turns are omitted. The frontend hides evaluation and reference sections whenever the response has `feedback_visible=false`. Exports are fetched with credentials and raw answers require opt-in.

## Screenshots

- [Desktop landing, light](phase8-screens/landing-light.png)
- [Desktop dashboard, dark](phase8-screens/dashboard-dark.png)
- [Mobile landing, light](phase8-screens/landing-mobile.png)

The dashboard image shows the genuine empty state from a synthetic local account. The API remained on the Phase 7 schema revision.
