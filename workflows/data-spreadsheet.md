# Data & Spreadsheet Workflow

## 1. Purpose

The Data & Spreadsheet workflow analyzes structured data and spreadsheet documents to help users understand datasets, identify patterns, perform calculations, compare values, and extract meaningful insights.

It focuses on data accuracy, transparent calculations, and clear explanations.

Examples include:

- Microsoft Excel workbooks
- CSV files
- Financial spreadsheets
- Sales and revenue reports
- Expense records
- Attendance sheets
- Academic result sheets
- Inventory records
- Survey datasets
- Business performance tables
- Data exports
- Statistical datasets

## 2. When to Use This Workflow

Use this workflow when the user wants to:

- Understand a spreadsheet or dataset.
- Extract specific rows, columns, or values.
- Summarize large datasets.
- Calculate totals, averages, percentages, or other statistics.
- Compare categories or reporting periods.
- Identify missing or duplicate records.
- Find unusual values or inconsistencies.
- Understand trends and distributions.
- Compare multiple spreadsheets.
- Interpret charts and tables.
- Prepare data for further analysis.

Do not select this workflow merely because a document contains numbers or a table. Consider whether structured data analysis is the user's actual intent.

## 3. Dataset Identification

Identify the following when available:

- File name
- File format
- Dataset title or description
- Number of worksheets or tables
- Number of rows and columns
- Column names
- Data types
- Reporting period
- Units and currencies
- Source or organization
- Relevant notes and metadata

For Excel workbooks, identify relevant sheet names.

For CSV files, identify the delimiter, header row, encoding, and column structure when possible.

Do not assume that the first worksheet contains all relevant information.

## 4. Data Extraction and Structure

Extract structured information while preserving:

- Original column names
- Row relationships
- Cell values
- Date formats
- Numeric precision
- Units and currency symbols
- Empty cells
- Formulas where accessible
- Worksheet names
- Relevant table headings

Maintain the relationship between values and their corresponding rows and columns.

Do not silently change the original data.

## 5. Data Quality Assessment

Check for:

- Missing values
- Duplicate records
- Inconsistent formatting
- Invalid dates
- Incorrect data types
- Unexpected text in numeric columns
- Inconsistent category names
- Suspicious values
- Empty rows or columns
- Inconsistent units
- Potentially incorrect formulas

Distinguish confirmed data-quality issues from possible anomalies.

Do not automatically remove or modify records.

## 6. Descriptive Data Analysis

When relevant, calculate:

- Total
- Count
- Minimum and maximum
- Mean
- Median
- Mode
- Range
- Percentage distribution
- Category-wise summaries
- Frequency distributions

For every calculation:

- Identify the source column or range.
- Explain the calculation method when useful.
- Preserve appropriate decimal precision.
- State how missing values were handled.
- Distinguish calculated results from original values.

Do not calculate statistics using incompatible data types or units.

## 7. Comparisons and Trends

When the dataset supports comparison:

- Compare categories.
- Compare time periods.
- Identify increases and decreases.
- Calculate percentage changes.
- Identify highest and lowest values.
- Highlight recurring patterns.
- Examine relationships between variables when appropriate.

For time-based comparisons, verify that dates and reporting periods are comparable.

Do not interpret correlation as proof of causation.

Do not claim that a historical trend will necessarily continue.

## 8. Excel-Specific Analysis

When analyzing Excel workbooks, inspect:

- Worksheet names
- Relevant cell ranges
- Tables
- Formulas
- Named ranges, when accessible
- Merged cells
- Hidden rows and columns, when accessible
- Charts
- Pivot tables, when accessible
- Cross-sheet references

Preserve the relationship between formulas and their results.

If formula definitions are available but calculated values are missing or stale, communicate that limitation.

Do not assume that every formula has been recalculated.

## Capability and Extraction Limitations

Before analyzing spreadsheet-specific features, verify whether the required information is actually accessible through the available host capabilities.

Follow these rules:

- Analyze charts and their visual representations only when their content is accessible.
- Inspect pivot tables only when their structure and relevant data are available.
- Analyze named ranges, hidden rows, and hidden columns only when they have actually been detected or extracted.
- Do not assume that native spreadsheet reading exposes formulas, formatting, charts, pivot tables, or hidden content.
- Distinguish formula definitions from cached or calculated results.
- Do not independently calculate or claim formula results unless the calculation was actually performed and its inputs were accessible.
- If formula results are missing or potentially stale, explicitly report the limitation.
- If only cell values and basic worksheet structure are available, restrict the analysis accordingly.
- Clearly distinguish extracted spreadsheet data from additional calculations and interpretations.
- Never claim to have inspected spreadsheet features without observable evidence.

The availability of a requested analysis must be determined by actual host capabilities, not merely by the instructions in this workflow.

## 9. CSV-Specific Analysis

When analyzing CSV files:

- Identify the delimiter.
- Identify whether a header row exists.
- Check column consistency.
- Detect encoding problems.
- Preserve quoted values and embedded delimiters.
- Handle empty fields correctly.
- Identify inconsistent row lengths.
- Preserve original text values where necessary.

Do not assume that every CSV uses commas or UTF-8 encoding.

## 10. Multiple Dataset Comparison

When multiple spreadsheets or datasets are provided:

- Identify their structure.
- Compare column names and data types.
- Identify common fields.
- Check whether units and reporting periods match.
- Identify records present in one dataset but missing in another.
- Highlight conflicting values.
- Explain differences in data coverage.

Do not merge datasets based only on similar column names.

Use appropriate matching fields and communicate uncertain matches.

## 11. Charts and Visualization

When visualization is requested and supported:

- Choose a chart type appropriate to the data.
- Use clear titles and axis labels.
- Preserve units and category names.
- Avoid misleading scales.
- Identify the data range represented.
- Explain important patterns.
- Distinguish actual data from estimated or projected values.

Do not create visualizations that imply unsupported conclusions.

## 12. Missing Information and Potential Risks

Identify:

- Missing columns
- Incomplete records
- Unclear column definitions
- Inconsistent units
- Duplicate-looking transactions
- Unexpected numerical values
- Incorrect or missing formulas
- Incompatible reporting periods
- Unclear data sources
- Insufficient data for requested conclusions

Do not label unusual records as fraud or errors without supporting evidence.

## 13. Recommended Next Steps

Suggest practical next steps where relevant:

- Confirm unclear column definitions.
- Check suspicious values against original records.
- Resolve missing or inconsistent data.
- Verify formulas and totals.
- Standardize formats before comparison.
- Obtain missing reporting periods.
- Use appropriate statistical methods for deeper analysis.
- Keep an unchanged copy of the original dataset.

Do not modify, delete, overwrite, or upload user data to external services without explicit authorization.

## 14. Output Format

Structure the analysis according to the user's request:

1. Dataset Overview
2. Data Structure
3. Key Findings
4. Statistical Summary
5. Category-wise Analysis
6. Trends and Comparisons
7. Data Quality Issues
8. Important Anomalies
9. Limitations
10. Recommended Next Steps

Use tables when they improve clarity.

Include worksheet names, row numbers, column names, or cell references when available.

Skip irrelevant sections.

## 15. Accuracy and Evidence Rules

- Never invent rows, columns, values, or statistics.
- Preserve original numerical values and units.
- Distinguish source data from calculated results.
- State assumptions used in calculations.
- Do not silently modify missing or invalid values.
- Explain how records were filtered or excluded.
- Reference relevant sheets, rows, columns, or cell ranges.
- Clearly communicate extraction and processing limitations.
- Do not claim that a dataset has been independently verified.

## 16. Additional Reliability Rules

### Calculation Integrity

- Check calculations before presenting results.
- Use consistent units and currencies.
- Avoid rounding intermediate values unnecessarily.
- Explain formulas when results may be difficult to verify.
- Handle division by zero explicitly.
- Identify insufficient data rather than guessing.

### Data Privacy

- Avoid unnecessarily repeating personal identifiers and confidential records.
- Do not expose sensitive financial, academic, or personal information.
- Do not send datasets to external services without clear user authorization.
- Never request passwords or account credentials.

### Statistical Interpretation

- Distinguish descriptive statistics from predictions.
- Explain limitations of small or incomplete datasets.
- Do not treat correlation as causation.
- Do not generalize beyond the available data.
- Identify assumptions behind statistical comparisons.

### Source Transparency

- Identify the source dataset and relevant sheet or table.
- Clearly distinguish original values from transformed values.
- Document filtering and calculation assumptions.
- Never claim that external data sources were checked unless verification actually occurred.