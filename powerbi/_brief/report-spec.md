# Report spec: budget plan

## 1. Identity

| | |
|---|---|
| **Readers** | Head of marketing and finance, on a laptop, once a month. Recruiters, for two minutes. |
| **Decision** | How to split each shop's ad budget between Google Search, Shopping and Meta |
| **After reading** | Approve the plan for the first shops, and start the Meta test |
| **File** | `powerbi/BudgetPlan.pbip`, six pages of 1280 × 720 |

## 2. Model binding

The report uses the semantic model in `powerbi/BudgetPlan.SemanticModel` by relative path. The model reads Parquet tables written by dbt from `powerbi/data`. The parameter `DataFolder` switches between the repository on the web and a local folder.

## 3. Decisions

- One question per page, written above the headline.
- Headlines are conclusions with numbers. They are measures, so they change with every filter.
- Every expected value is shown with its 95% interval. The interval is computed live from 500 versions of the effects.
- The simulator starts at Meta −20%, so the page explains itself before anybody touches it.
- The first page shows the plan for a limit of 20%. The reader can choose 5% to 30%.

## 4. Narrative

| Page | Question | Answer |
|---|---|---|
| Decision | Where should the ad budget go next? | What to move, in which shops, and what it is worth |
| Simulator | What if we change a channel ourselves? | One change for all shops helps some and hurts others |
| Evidence | Why believe these numbers? | Four checks that could each have said no |
| Next test | What should we test first? | Meta, in the one shop where the effect is large enough to see |
| Data quality | Can the data be trusted? | What was counted twice, what was done, which tests guard it |
| Business (drill-through) | What changes in one business? | Budget, sales and the next dollar of one shop |

## 5. Tone and signature

**Tone:** a calm finance paper. Dark navigation, white cards, one teal for "this is the plan".
**Signature:** the interval. Every estimate carries its line, from the bars down to a small picture in each table row.

## 6. Design system

| Role | Colour |
|---|---|
| Ink and navigation | `#14213D` |
| Accent: the plan, the recommended option | `#12907F` |
| Problem or loss | `#C4572E` |
| Comparison, context | `#A9AFBC` |
| Google Search, Shopping, Meta (only where channels are compared) | `#1F4E9E`, `#12907F`, `#D9762B` |
| Page, card | `#F5F7F9`, `#FFFFFF` |

Segoe UI. Headline 19 pt, card title 12 pt, body 9 to 10 pt, key figure 22 pt. Bars start at zero, no second axis, no gauge. Colour never stands alone: signs, labels or position say the same.

## 7. Model requirements

- 30 tables, 27 relationships, 143 measures in display folders, every measure with a description.
- What-if tables for the three channels and the margin.
- `Plan Gain Draw` and `Response Draw` with 500 versions, for intervals of any selection.
- Text measures for headlines, notes and card titles.

## 8. Implementation notes

- The Power BI files are written by a script and checked with `powerbi-report-author validate`: 0 errors, 0 warnings.
- Every number on the pages was computed again from the Parquet tables with SQL, without DAX, for the default view and for several filters.
- Filter pane hidden. Filters are on the page, where the reader can see them.
- The layout below is read back from the finished report.

## 9. Canonical design contract

```yaml
Design Brief:
  generated_by: powerbi-report-cli
  contract_version: 1
  mode: greenfield
  design_identity:
    tone: "Calm finance paper: dark navigation rail, white cards, one teal accent"
    signature: "Every estimate carries its 95% interval, from bars down to table rows"
  archetype: Executive
  navigation_model: page_navigator
  color_map:
    - measure: "_Measures[Extra Sales]"
      color: "#12907F"
      tint: "#BDE3DC"
    - measure: "_Measures[Money Moved]"
      color: "#A9AFBC"
      tint: "#DDE0E8"
    - measure: "_Measures[Next Dollar Return]"
      color: "#12907F"
      tint: "#BDE3DC"
    - measure: "_Measures[Meta spend]"
      color: "#D9762B"
      tint: "#F3D9C3"
  pages:
    - name: "Decision"
      role: landing
      archetype: Executive
      layout_variant: A
      variant_rationale: "One recommended plan with four figures and a ranked list of shops: the list is the hero because it is what gets approved."
      navigation:
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F5F7F9"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [1, 2, 3, 6]
            cardVisual_1: [3, 3, 13, 5]
            tableEx_1: [3, 5, 9, 13]
            barChart_1: [9, 5, 13, 9]
            advancedSlicerVisual_1: [1, 6, 3, 8]
            slicer_1: [1, 8, 3, 10]
            clusteredBarChart_1: [9, 9, 13, 13]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: cardVisual_1, region: cardVisual_1, kind: cardVisual, field_bindings: ["Extra Sales", "Money Moved", "Businesses Changed", "Extra Profit per Year"] }
          - { id: tableEx_1, region: tableEx_1, kind: tableEx, field_bindings: ["Business.Business", "Search in Plan", "Shopping in Plan", "Meta in Plan", "Extra Sales", "Gain Interval"] }
          - { id: barChart_1, region: barChart_1, kind: barChart, field_bindings: ["Channel Group.Channel Group", "Cut", "Raised"] }
          - { id: advancedSlicerVisual_1, region: advancedSlicerVisual_1, kind: advancedSlicerVisual, field_bindings: ["Shift Cap.Largest Change"] }
          - { id: slicer_1, region: slicer_1, kind: slicer, field_bindings: ["Business.Category"] }
          - { id: clusteredBarChart_1, region: clusteredBarChart_1, kind: clusteredBarChart, field_bindings: ["Strategy.Strategy", "Strategy Gain"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 114
          empty_cell_pct: 5
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
    - name: "Simulator"
      role: detail
      archetype: Analytical
      layout_variant: B
      variant_rationale: "Four inputs change every visual, so they sit on top in one row and the answers follow below."
      navigation:
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F5F7F9"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [1, 2, 3, 6]
            slicer_1: [3, 3, 5, 5]
            slicer_2: [5, 3, 8, 5]
            slicer_3: [8, 3, 10, 5]
            slicer_4: [10, 3, 13, 5]
            cardVisual_1: [3, 5, 13, 7]
            slicer_5: [1, 6, 3, 8]
            lineChart_1: [3, 7, 7, 13]
            clusteredBarChart_1: [7, 7, 10, 13]
            barChart_1: [10, 7, 13, 13]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: slicer_1, region: slicer_1, kind: slicer, field_bindings: ["Search Change.Value"] }
          - { id: slicer_2, region: slicer_2, kind: slicer, field_bindings: ["Shopping Change.Value"] }
          - { id: slicer_3, region: slicer_3, kind: slicer, field_bindings: ["Meta Change.Value"] }
          - { id: slicer_4, region: slicer_4, kind: slicer, field_bindings: ["Gross Margin.Value"] }
          - { id: cardVisual_1, region: cardVisual_1, kind: cardVisual, field_bindings: ["Simulated Spend Change", "Simulated Extra Sales", "Simulated Profit", "Chance of More Profit"] }
          - { id: slicer_5, region: slicer_5, kind: slicer, field_bindings: ["Business.Category"] }
          - { id: lineChart_1, region: lineChart_1, kind: lineChart, field_bindings: ["Spend Change.Value", "Profit if Search Changes", "Profit if Shopping Changes", "Profit if Meta Changes", "Search Now", "Shopping Now"] }
          - { id: clusteredBarChart_1, region: clusteredBarChart_1, kind: clusteredBarChart, field_bindings: ["Channel Group.Channel Group", "Next Dollar Return", "Next Dollar Return After"] }
          - { id: barChart_1, region: barChart_1, kind: barChart, field_bindings: ["Business.Business", "Simulated Profit"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 110
          empty_cell_pct: 8
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
    - name: "Evidence"
      role: detail
      archetype: Comparative
      layout_variant: C
      variant_rationale: "Four independent checks of equal weight, so four equal cards that are read in order."
      navigation:
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F5F7F9"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [1, 2, 3, 6]
            lineChart_1: [3, 3, 8, 8]
            clusteredBarChart_1: [8, 3, 13, 8]
            clusteredBarChart_2: [3, 8, 8, 13]
            clusteredBarChart_3: [8, 8, 13, 13]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: lineChart_1, region: lineChart_1, kind: lineChart, field_bindings: ["Event Study.Weeks from the Switch", "Sales Change after the Switch"] }
          - { id: clusteredBarChart_1, region: clusteredBarChart_1, kind: clusteredBarChart, field_bindings: ["Channel Group.Channel Group", "Share Confirmed by Switches"] }
          - { id: clusteredBarChart_2, region: clusteredBarChart_2, kind: clusteredBarChart, field_bindings: ["Forecast Check.Forecast", "Forecast Miss"] }
          - { id: clusteredBarChart_3, region: clusteredBarChart_3, kind: clusteredBarChart, field_bindings: ["Strategy.Strategy", "Judged Gain"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 106
          empty_cell_pct: 12
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
    - name: "Next test"
      role: detail
      archetype: Executive
      layout_variant: B
      variant_rationale: "Nine candidates compared on two values: paired bars as the hero, the decision rule beside them."
      navigation:
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F5F7F9"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [1, 2, 3, 6]
            cardVisual_1: [3, 3, 13, 5]
            clusteredBarChart_1: [3, 5, 8, 13]
            advancedSlicerVisual_1: [1, 6, 3, 7]
            tableEx_1: [8, 8, 13, 13]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: cardVisual_1, region: cardVisual_1, kind: cardVisual, field_bindings: ["Best Chance", "Best Smallest Drop", "Best Spend Paused", "Best Sales at Risk"] }
          - { id: clusteredBarChart_1, region: clusteredBarChart_1, kind: clusteredBarChart, field_bindings: ["Business.Business", "Expected Drop", "Smallest Drop It Can See"] }
          - { id: advancedSlicerVisual_1, region: advancedSlicerVisual_1, kind: advancedSlicerVisual, field_bindings: ["Geo Test.Test Weeks"] }
          - { id: tableEx_1, region: tableEx_1, kind: tableEx, field_bindings: ["Business.Business", "Country.Country", "Chance to Detect", "Meta Spend Paused", "Sales at Risk"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 93
          empty_cell_pct: 22
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
    - name: "Data quality"
      role: detail
      archetype: Operational
      layout_variant: A
      variant_rationale: "A bridge explains the size of the problem, the list names each issue with its guard."
      navigation:
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F5F7F9"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [1, 2, 3, 6]
            waterfallChart_1: [3, 3, 9, 8]
            clusteredBarChart_1: [9, 3, 13, 8]
            tableEx_1: [3, 8, 13, 13]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: waterfallChart_1, region: waterfallChart_1, kind: waterfallChart, field_bindings: ["Order Step.Step", "Orders by Step"] }
          - { id: clusteredBarChart_1, region: clusteredBarChart_1, kind: clusteredBarChart, field_bindings: ["dbt Test.Kind", "Tests Passed"] }
          - { id: tableEx_1, region: tableEx_1, kind: tableEx, field_bindings: ["Data Issue.Issue", "Affected", "Data Issue.Unit", "Data Issue.Treatment", "Data Issue.Guarded By"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 106
          empty_cell_pct: 12
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
    - name: "Business"
      role: drillthrough
      archetype: Analytical
      layout_variant: A
      variant_rationale: "One shop over time: two long charts, with the plan of that shop beside them."
      navigation:
        - { element: button, action: Back }
        - { element: page_navigator, action: PageNavigation }
      page_background: "#F5F7F9"
      layout_contract:
        canvas: { width: 1280, height: 720, margin: 24, gutter: 16, snap: 2 }
        grid:
          columns: 12
          rows: 12
          regions:
            pageNavigator_1: [1, 2, 3, 6]
            cardVisual_1: [3, 3, 13, 5]
            columnChart_1: [3, 5, 9, 9]
            clusteredBarChart_1: [9, 5, 13, 9]
            actionButton_1: [1, 6, 3, 7]
            lineChart_1: [3, 9, 9, 13]
            tableEx_1: [9, 9, 13, 13]
        placements:
          - { id: pageNavigator_1, region: pageNavigator_1, kind: pageNavigator, field_bindings: [] }
          - { id: cardVisual_1, region: cardVisual_1, kind: cardVisual, field_bindings: ["Weekly Net Sales", "Weekly Spend", "Money Moved", "Extra Sales"] }
          - { id: columnChart_1, region: columnChart_1, kind: columnChart, field_bindings: ["Date.Month", "Ad Spend, Full Months", "Channel Group.Channel Group"] }
          - { id: clusteredBarChart_1, region: clusteredBarChart_1, kind: clusteredBarChart, field_bindings: ["Channel Group.Channel Group", "Next Dollar Return"] }
          - { id: actionButton_1, region: actionButton_1, kind: actionButton, field_bindings: [] }
          - { id: lineChart_1, region: lineChart_1, kind: lineChart, field_bindings: ["Date.Month", "Net Sales, Full Months"] }
          - { id: tableEx_1, region: tableEx_1, kind: tableEx, field_bindings: ["Channel Group.Channel Group", "Current Spend", "Planned Spend", "Planned Change"] }
        space_audit:
          content_cell_count: 120
          placed_cell_count: 108
          empty_cell_pct: 10
          unplaced_regions: []
          balance_rationale: "Cards fill the page edge to edge. Cells without a visual hold headlines and card titles."
  interaction_pattern:
    drill_targets: [Business]
    cross_filter_rules: Filter
  accessibility:
    alt_text_strategy: "headline and structure"
    contrast_notes: "Body text at least 4.5:1 on cards. Series colours checked for colour-blind readers, and labelled."
  theme:
    base: custom theme in StaticResources
    user_overrides: none
```
