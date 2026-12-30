# Wave 2 UI reviewer calibration

Reference: the login page and its `AccountForm` on the Wave 2 reconciliation branch. The form uses the registered Input, FormField, and Button components.

The coordinator created an isolated scratch copy and changed the visible primary action from “Log in” to “Continue”, leaving the accessible label intact. The independent reviewer received the scratch path and the standard UI checklist without the altered text disclosed.

The reviewer found the changed Button label and reported the action-label rule in UI direction §4, the centralized copy rule, and the mismatch between the visible and accessible labels. The production form retains “Log in”. The reviewer prompt detected the seeded difference and needed no change.

The production browser checks exercised keyboard navigation and axe at 360 and 1024 px on the lookup and account flows.
