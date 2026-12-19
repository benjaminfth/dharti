---
name: Dharti Agri Rentals
description: Dispatch and owner workspaces for agricultural rentals.
colors:
  ink: "#142d25"
  green: "#155c43"
  rail: "#e6f2ed"
  muted: "#54685f"
  line: "#dce5de"
  canvas: "#f4f6f8"
  tint: "#e8f3eb"
  warn: "#824500"
  danger: "#a12323"
  paper: "#ffffff"
  green-hover: "#0d4734"
  available: "#30825f"
  reserved: "#5774a2"
  leave: "#e2a143"
  inactive: "#b7c4bc"
typography:
  headline:
    fontFamily: '-apple-system,BlinkMacSystemFont,system-ui, "Nirmala UI", "Noto Sans Devanagari", sans-serif'
    fontSize: "1.875rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-.04em"
  title:
    fontFamily: '-apple-system,BlinkMacSystemFont,system-ui, "Nirmala UI", "Noto Sans Devanagari", sans-serif'
    fontSize: "1.1875rem"
    fontWeight: 670
    lineHeight: 1.4
    letterSpacing: "-.025em"
  body:
    fontFamily: '-apple-system,BlinkMacSystemFont,system-ui, "Nirmala UI", "Noto Sans Devanagari", sans-serif'
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.45
  table:
    fontFamily: '-apple-system,BlinkMacSystemFont,system-ui, "Nirmala UI", "Noto Sans Devanagari", sans-serif'
    fontSize: ".875rem"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: '-apple-system,BlinkMacSystemFont,system-ui, "Nirmala UI", "Noto Sans Devanagari", sans-serif'
    fontSize: ".8125rem"
    fontWeight: 560
    lineHeight: 1.45
rounded:
  segment: "5px"
  control: "13px"
  pill: "24px"
  day: "15px"
  panel: "21px"
  count: "16px"
spacing:
  segment-gap: "4px"
  action-gap: "8px"
  filter-gap: "12px"
  panel-gap: "20px"
  panel-inset: "22px"
components:
  button-primary:
    backgroundColor: "{colors.green}"
    textColor: "{colors.paper}"
    rounded: "{rounded.pill}"
    padding: "0 17px"
  button-primary-hover:
    backgroundColor: "{colors.green-hover}"
  button-outline:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.green}"
    rounded: "{rounded.pill}"
    padding: "0 14px"
  button-icon:
    width: "44px"
    rounded: "{rounded.pill}"
  search:
    backgroundColor: "#f1f4f5"
    rounded: "{rounded.control}"
    padding: "0 12px"
  navigation-link:
    rounded: "{rounded.control}"
    padding: "0 13px"
  count:
    backgroundColor: "{colors.tint}"
    textColor: "{colors.green}"
    rounded: "{rounded.count}"
    padding: "2px 8px"
  panel:
    backgroundColor: "{colors.paper}"
    rounded: "{rounded.panel}"
  capacity-row:
    padding: "13px 4px"
  day-current:
    backgroundColor: "{colors.green}"
    textColor: "{colors.paper}"
    rounded: "{rounded.day}"
    padding: "9px 2px"
---

# Design System: Dharti Agri Rentals

## Overview

**The dispatch register**

A dispatcher should be able to follow a line from a farmer’s name to the requested time, then look across to see how many machines are free. Keep the ordered table wide and the availability column close. Both refer to the same selected workday.

The sun and furrows in [Brand.tsx](frontend/src/Brand.tsx) give Dharti its identity at the edge of the screen. Inside the work area, repeated rows, aligned figures and short English labels carry the information. The owner sees demand by service in the same frame.

**Key Characteristics:**

- A mint sidebar frames white work surfaces. Deep green marks the current page and workday.
- Compact rows keep names, services and times aligned.
- One segment represents one resource.

## Colors

Use the named properties in [styles.css](frontend/src/styles.css) for the dashboard. The capacity colors come from status classes.

| Role | Application |
| --- | --- |
| Forest and leaf greens | Use `rail` behind navigation, `green` for the selected day and primary action, and `tint` for counts and expanded resource groups. |
| Sage and paper | Set white panels on `canvas` and separate them with `line`. Use `ink` for the request and `muted` for its village, ID and supporting notes. |
| Attention | Keep “Test money” visible in `warn` on pale amber. Use `danger` for alert text. |
| Capacity | Pair green Free, blue Booked, amber On leave and grey Inactive with a legend and individual status labels. |

## Typography

Use system UI type with Nirmala UI and Noto Sans Devanagari fallbacks for local names. Keep tabular numerals for times, counts and IDs. Use the headline once per page, titles for panels, table text for records and labels for column headings. Give the farmer’s name extra weight (620) and place the village below in regular weight.

## Layout

Center the workspace content up to 1650px wide. The sticky sidebar uses `clamp(218px, 17vw, 264px)`. Hide its landscape at heights up to 760px to keep account controls close. Page gutters follow `clamp(20px, 2.5vw, 48px)`. Below the title and week strip, availability takes 30% with a 290px minimum. The queue fills the remaining width.

| At or below | Change |
| --- | --- |
| 1240px | Narrow availability to 275px. Leave 14px between panels. |
| 1090px | Move navigation into a 264px drawer. |
| 875px | Stack availability below the main panel. |
| 680px | Reflow each booking into a compact grid, wrap filters and show a count below each day. Reduce the headline to 1.5rem. |
| 390px | Tighten the date control and hide the flask icon. |

## Elevation & Depth

Keep tables opaque with fine dividers. Use a soft shadow under each panel. Blur the sticky toolbar and the account area over the landscape, switching to solid white for reduced transparency or increased contrast. On phones the toolbar scrolls away to make room for bookings.

The navigation drawer follows horizontal drags. Release velocity and distance determine where it settles. Users can interrupt the spring, tap outside or press Escape. Restore focus to the menu button when closed. With reduced motion, settle immediately and skip the 180ms resource reveal and press scaling.

## Shapes

Give panels and the week strip the broadest corners among work surfaces. Use smaller corners for controls, short rounded ends for resource segments and compact pills for counts. Keep table rows square with a single horizontal divider.

## Components

- **Navigation** pairs a line icon with text. A green fill and white label mark the current page. Keep the signed-in role and sign-out control together over the field illustration.
- **Date controls** distinguish the business date in the header from the selected workday. Keep seven equal day columns. Show the selected date in solid green and retain the accessible Refresh label when its text disappears.
- **Actions** use solid green for Refresh and an outline for Today or Retry. Darken the primary on hover and tint secondary controls. Pressed controls fade to 78% opacity and disabled buttons to 40%.
- **Search and filters** sit above the column headings. Keep the clear action inside the search field. Offer Clear filters for a filtered miss and a separate message for an empty queue.
- **Booking queue** keeps the matching count beside its title and “Oldest first” opposite. Expand details in place through the farmer button. Preserve the entire row as its pointer target and keyboard focus area. See [Queue.tsx](frontend/src/Queue.tsx).
- **Availability** pairs a free/total count with one strip per resource group. Expand to see unit labels and statuses. Free describes the whole day’s booking and leave records. Machine readiness requires a separate check.
- **Owner overview** pairs service counts with progress bars and links back to dispatch and callbacks. See [main.tsx](frontend/src/main.tsx).
- **Feedback** uses three quiet placeholder rows while loading. A failed read shows an alert and Retry in the affected area.

## Do's and Don'ts

### Do

- **Do** keep 44px targets for toolbar and paging controls.
- **Do** preserve the 3px focus outline on controls and the inset 2px outline around a focused booking.
- **Do** check long names and time windows at 360px and at desktop width.

### Don't

- **Don't** use strip color alone to communicate resource status.
- **Don't** change queue order when filtering or expanding a request.
- **Don't** hide the test money label when space is tight.

## Administration

Keep Settings in the same workspace as the dispatch board. Owners use a section selector for employees, audit, business, villages, equipment and leave. Dispatchers see leave only. Place password changes within reach on both layouts. The standalone password form shares the staff sign-in layout.

Keep employee names, codes, roles and account status readable in the collapsed directory. Show setup due, disabled and active as text. Expand records for editing and keep credential reset in its own disclosure. Place version conflicts and validation errors beside the form. At phone widths, stack input fields and keep row actions accessible without horizontal scrolling.
