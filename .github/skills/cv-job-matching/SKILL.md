---
name: cv-job-matching
description: Assess evidence-based semantic alignment between a PDF CV and a job description, then suggest truthful tailoring when the match exceeds 80%.
---

# CV and job matching

Assess how well the candidate's demonstrated experience meets the job's requirements, not how many words the documents share. Treat exact keyword overlap as supporting evidence only.

## Inputs

- A PDF CV with selectable text.
- A job description supplied as pasted text or as a publicly accessible HTTP(S) job-page URL.

## Workflow

1. Extract the CV text and job-description text. If extraction fails or the description is empty, report the issue rather than guessing.
2. Break the job description into distinct, assessable requirements: responsibilities, skills, qualifications, domain knowledge, and expected scope or seniority. Separate explicit must-haves from preferred qualifications when the description identifies them. Exclude employer boilerplate such as equal-opportunity statements, compensation, and benefits.
3. For each requirement, look for evidence in the CV based on meaning and context. Recognize reasonable synonyms, equivalent terminology, and transferable experience when the underlying capability is genuinely demonstrated. For example, coordinating delivery across teams may evidence cross-functional project coordination even if that phrase is absent.
4. Do not treat superficial word similarity as proof. Preserve important distinctions between tools, credentials, levels of expertise, industries, and responsibility scope. A higher completed degree can satisfy a lower degree-level minimum, but do not assume it satisfies a stated field-of-study requirement unless the CV supports that field. Education alone is not evidence of work experience. Do not infer a qualification solely from a job title or an unexplained keyword.
5. For software-development duration requirements, total dated roles listed in the CV's Experience section when the CV does not state a total. Merge overlapping date ranges so concurrent roles are not double-counted, and exclude education dates. Do not apply this total-tenure inference to unrelated domains such as infrastructure; use directly relevant experience evidence for those requirements.
6. Classify each requirement as:
   - **Met**: clear, relevant CV evidence demonstrates it.
   - **Partially met**: related evidence exists, but scope, depth, recency, or a specific aspect is unclear or incomplete.
   - **Not evidenced**: the CV does not provide relevant support. This does not prove the candidate lacks the qualification.
7. Assign each must-have requirement weight 2 and each preferred or other requirement weight 1. Calculate the estimate as `100 * sum(requirement weight * evidence credit) / sum(requirement weights)`, using evidence credit 1 for met, 0.5 for partially met, and 0 for not evidenced. Round to the nearest whole percentage. If the description does not distinguish must-haves, give requirements equal weight. Do not count repeated mentions as additional evidence or allow repeated keywords to inflate the score.
8. Support the assessment with concise CV evidence and explain partial or missing matches. Keep the distinction between "not evidenced in the CV" and "candidate does not have this" explicit.
9. Explain that the percentage is an evidence-based estimate, not a hiring prediction. It depends on the information and clarity of the supplied documents.
10. Only when the estimate is greater than 80%, suggest ways to tailor the CV by surfacing existing relevant experience, making transferable skills clearer, and adding supported outcomes or metrics. Identify missing requirements candidly; do not imply that wording changes can replace missing experience.
11. Never advise adding a skill, qualification, experience, or metric unless it is true and supported by the candidate's information. Phrase uncertain recommendations with "if accurate".
