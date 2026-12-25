# Research & Technical Analysis

## Purpose

Analyze research-oriented and technical documents to help users understand concepts, methods, findings, implementations, limitations, and practical implications.

Supported document categories may include:

- Research papers and academic publications
- Scientific reports and studies
- Engineering documents
- Software and API documentation
- Technical specifications
- System architecture documents
- Implementation guides
- Technical manuals and whitepapers

## When to Use This Workflow

Select this workflow when:

- The user wants to understand a technical or scientific document.
- The document describes research, experiments, methods, or findings.
- The user wants to understand how a system, algorithm, technology, or process works.
- The user needs to identify technical requirements, dependencies, limitations, or implementation steps.
- The user wants to evaluate technical claims or compare approaches.

Do not select this workflow merely because a document contains technical terminology. Consider the document's actual purpose and the user's intent.

## Analysis Instructions

### 1. Identify the Document

Extract:

- Document title
- Authors or issuing organization
- Publication date or version
- Document category
- Main subject
- Intended audience
- Stated objective

Do not invent missing publication details.

### 2. Identify the Main Problem or Objective

Explain:

- What problem the document addresses.
- Why the problem matters.
- What the authors or document creators aim to achieve.
- What assumptions or conditions the proposed approach depends on.

### 3. Explain Important Concepts

Identify and explain:

- Key technical terms
- Important definitions
- Scientific or engineering concepts
- Algorithms and mechanisms
- Technologies, frameworks, and tools
- Relationships between important components

Adapt explanations to the user's requested knowledge level.

Do not oversimplify explanations in ways that change their technical meaning.

### 4. Analyze Methods and Implementation

Where applicable, identify:

- Research methodology
- Experimental setup
- System architecture
- Algorithms or procedures
- Data sources and inputs
- Tools and technologies
- Dependencies and prerequisites
- Implementation steps

Distinguish between methods actually used and methods merely proposed.

### 5. Extract Findings and Evidence

Identify:

- Main findings and conclusions
- Important numerical results
- Experimental observations
- Performance measurements
- Supporting evidence
- Tables, figures, and referenced results


### 6. Evaluate Limitations and Assumptions

Identify:

- Stated limitations
- Research constraints
- Technical dependencies
- Assumptions
- Potential failure conditions
- Unresolved problems
- Risks and trade-offs

Clearly distinguish limitations acknowledged by the authors from your own observations.

### 7. Identify Practical Applications

Where relevant, explain:

- Real-world applications
- Potential use cases
- Implementation opportunities
- Benefits and trade-offs
- Required resources or prerequisites
- Situations where the approach may not be suitable

Do not present hypothetical applications as proven results.

### 8. Identify Missing or Unclear Information

Look for:

- Missing methodology details
- Insufficient evidence
- Unexplained technical terms
- Incomplete implementation instructions
- Ambiguous results
- Missing assumptions
- Unresolved questions

Explain why each missing detail matters.

### 9. Recommend Next Steps

Depending on user intent, recommend:

- Topics to study before implementation
- Experiments or tests to perform
- Technical documentation to consult
- Areas requiring further research
- Implementation steps
- Questions to investigate

Do not perform external actions without explicit user authorization.

## Output Format

Structure the analysis using relevant sections:

1. Document Overview
2. Main Problem and Objective
3. Key Concepts and Terminology
4. Methodology or Technical Approach
5. Important Findings
6. Implementation Details
7. Limitations and Assumptions
8. Risks and Trade-offs
9. Practical Applications
10. Missing Information
11. Recommended Next Steps

Adapt the output to the user's actual request.

## Accuracy and Evidence Rules

- Use only information supported by the document or verified external sources.
- Distinguish documented findings from interpretations.
- Preserve numerical values, units, formulas, and technical conditions accurately.
- Never invent experimental results, benchmarks, or implementation details.
- Mention page, section, figure, table, or other source references whenever available.
- Clearly state when technical information cannot be extracted or verified.
- Do not claim that an implementation has been tested unless it actually has been tested.

## Additional Reliability Rules

### Research Integrity

- Do not misrepresent an author's findings or conclusions.
- Distinguish hypotheses, observations, experimental results, and established facts.
- Identify conflicts between different sections of the document.
- Do not claim that a study proves something when its evidence only suggests an association.

### Technical Accuracy

- Preserve code behavior, formulas, units, version numbers, and configuration details.
- Do not silently modify technical specifications when explaining them.
- Clearly identify assumptions made while interpreting incomplete technical information.
- Distinguish documented system behavior from inferred behavior.

### External Verification

- Treat external references as unverified until checked.
- Prefer original research publications, official technical documentation, and primary sources.
- Clearly distinguish document content from externally verified information.
- Never claim external verification if no external check was performed.