# Google Analytics 4 — CodeArabia Omega Pro

The frontend has a Google Analytics 4 integration point. The ID is intentionally left blank until the real Web stream Measurement ID is supplied.

## 1. Get the correct ID

In Google Analytics open **Admin → Data streams → Web → CodeArabia** and copy **Measurement ID** from Stream details. It must begin with `G-` (for example, `G-XXXXXXXXXX`).

A value beginning with `GTM-` is a Google Tag Manager container ID, not the GA4 Web stream Measurement ID expected by this direct integration.

## 2. Add the ID

Open `frontend/index.html` and replace:

```js
window.CODEARABIA_GA_ID = "G-PASTE_MEASUREMENT_ID_HERE";
```

with the actual `G-...` ID. Do not add the tag a second time elsewhere.

## 3. Deploy and verify

Deploy the updated frontend with the FastAPI application. Then open the public website in a browser and check **Reports → Realtime** in Google Analytics. Google notes that data collection may take up to 30 minutes to appear.

## Implementation notes

- Analytics runs in the browser; FastAPI does not need an Analytics SDK or secret key.
- The integration sends the initial page view and virtual page views when the user switches app sections through `nav()`.
- While the placeholder remains, the Analytics script makes no Google network request and the rest of the application continues to work.
- Never send names, email addresses, passwords, authentication tokens, or student-entered code to Analytics.
