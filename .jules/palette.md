## 2026-10-09 - Accessible Tab Navigation & Live Status Regions
**Learning:** Tabbed interfaces in vanilla HTML/JS applications often lack WAI-ARIA tab semantics (`role="tablist"`, `role="tab"`, `aria-selected`, `role="tabpanel"`), preventing screen reader users from identifying active tabs. Additionally, dynamic status response containers need `role="status"` and `aria-live="polite"` so state updates (like transfer results or online status) are immediately announced to assistive technologies.
**Action:** Always complement JS tab switching logic with `aria-selected` attribute updates, link panels with `aria-controls` and `aria-labelledby`, and ensure dynamic feedback areas use `aria-live="polite"`.

## 2026-10-14 - Accessible HTML Tabs and Dynamic Form Feedback
**Learning:** In custom HTML tab interfaces and async forms, screen readers and keyboard users need explicit ARIA roles (`role="tablist"`, `role="tab"`, `role="tabpanel"`), synced `aria-selected` attributes, `aria-live="polite"` status containers, and disabled loading states on submit buttons to prevent double submissions and provide clear operational feedback.
**Action:** When working on HTML/JS tab containers and async submission forms, always pair semantic tab attributes with synced `aria-selected` state changes, `aria-live` regions for status updates, and interactive loading states.
