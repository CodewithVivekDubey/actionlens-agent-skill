# Student Opportunity Analysis

## Purpose

Analyze documents related to student and professional opportunities, including:

- Scholarships and financial assistance
- Internships and job opportunities
- Hackathons and competitions
- Fellowships and training programs
- Admissions and educational opportunities

The objective is to help users understand opportunity details, evaluate requirements, identify potential eligibility gaps, and determine practical next steps.

## When to Use This Workflow

Select this workflow when:

- The document describes an opportunity a person can apply for.
- The user wants to understand eligibility or application requirements.
- The user wants to identify deadlines, required documents, benefits, or selection criteria.
- The user wants help reviewing an application notice or opportunity announcement.

Do not select this workflow merely because a document mentions students or contains a job or internship posting. Select it when the user's primary objective is to evaluate or pursue the opportunity itself—for example, its eligibility, compensation, deadlines, application steps, or conditions. If the primary objective is to assess the user's own resume, qualifications, role fit, application materials, skill gaps, or career development, select Resume & Career instead. Recruiter or hiring-team analysis of candidate resumes, role-related qualifications, or recruitment practices also belongs in Resume & Career. When both opportunity analysis and career-fit analysis are requested, select one primary workflow from the user's explicit objective and add the other only when it materially improves the analysis.

## Analysis Instructions

### 1. Identify the Opportunity

Extract:

- Opportunity name
- Organization or issuing authority
- Opportunity category
- Intended applicants
- Main purpose
- Benefits or rewards

### 2. Analyze Eligibility

Identify all stated eligibility requirements, including:

- Educational qualifications
- Current academic year or semester
- Institution or university requirements
- Academic performance criteria
- Age restrictions
- Location or nationality restrictions
- Income requirements, where applicable
- Other mandatory conditions

Separate confirmed eligibility criteria from information that is missing or unclear.

Never assume the user meets a requirement without sufficient information.

### 3. Identify Important Dates

Extract:

- Application opening date
- Application deadline
- Examination or interview dates
- Result announcement dates
- Other important milestones

Preserve the dates exactly as stated in the source.

If a date or year is ambiguous, explicitly flag it.

### 4. Identify Required Documents

List all documents or information applicants must provide.

Examples:

- Academic marksheets
- Identity proof
- Income certificate
- Bank details or bank documents
- Resume or CV
- Statement of purpose
- Recommendation letters
- Photographs
- Other supporting documents

Distinguish mandatory documents from optional documents.

### 5. Understand the Application Process

Explain:

- Where to apply
- How to apply
- Application stages
- Required forms or submissions
- Verification requirements
- Selection process
- Any stated application fees

Do not invent application links or procedures.

### 6. Identify Benefits and Obligations

Extract:

- Scholarship amount or financial benefits
- Internship duration or job conditions
- Stipends or rewards
- Training or certification benefits
- Participation requirements
- Reporting or documentation obligations
- Other conditions attached to receiving the benefit

Preserve exact amounts and conditions.

### 7. Identify Risks and Missing Information

Look for:

- Contradictory eligibility conditions
- Missing deadlines
- Unclear payment conditions
- Incomplete application instructions
- Hidden or easily overlooked restrictions
- Unclear selection criteria
- Important information that applicants should verify

Do not label an opportunity fraudulent or legitimate without sufficient evidence.

### 8. Recommend Next Steps

Provide practical actions based on the document.

Examples:

- Check whether the applicant meets mandatory criteria.
- Prepare missing documents.
- Confirm unclear requirements with the issuing organization.
- Verify application details through an official source when necessary.
- Prepare the application before the deadline.

Do not submit applications or perform external actions without explicit user authorization.

## Output Format

Structure the analysis using these sections when relevant:

1. Opportunity Overview
2. Eligibility Requirements
3. Eligibility Gaps or Information Needed
4. Important Dates and Deadlines
5. Required Documents
6. Application Process
7. Benefits and Conditions
8. Risks and Missing Information
9. Recommended Next Steps

Adapt the output to the user's actual request. Do not force irrelevant sections into every response.

## Accuracy Rules

- Use only information supported by the document or verified external sources.
- Clearly distinguish document facts from interpretations.
- Never invent eligibility criteria, dates, amounts, or application instructions.
- Preserve important conditions and exceptions.
- Mention page or section references whenever available.
- Clearly state when information cannot be extracted or verified.
- Do not claim that an applicant is eligible or ineligible when required personal information is missing.


## Additional Reliability Rules

### Conflicting Information

- Identify conflicting dates, amounts, eligibility conditions, and instructions.
- Report both conflicting statements with their source references when available.
- Do not silently choose one version.
- Recommend confirmation from the issuing organization.

### External Verification

- Treat links and contact details inside a document as unverified until checked.
- Prefer the issuing organization's official website for verification.
- Clearly distinguish information found in the document from information verified externally.
- Never claim verification if no external check was performed.

### Eligibility Assessment

When sufficient applicant information is available, classify each requirement as:

- Meets stated criteria
- Does not meet stated criteria
- Cannot determine from available information

These three outcomes apply to each formal opportunity-eligibility criterion. Do not use `Partially Meets` as a formal eligibility outcome. If Resume & Career is used as a supporting workflow, keep its separate role-fit assessment (`Meets`, `Partially Meets`, `Does Not Meet`, or `Cannot Determine`) distinct from this formal eligibility assessment. `Partially Meets` describes the strength or completeness of career evidence against a role requirement; it does not mean that a formal eligibility condition is partially satisfied. Do not combine or silently translate the two classification scales.

Do not give a definitive overall eligibility conclusion when mandatory information is missing.