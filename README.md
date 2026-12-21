# CV Job Matcher

A local Streamlit app that compares a CV PDF with a pasted job description or a public job-page URL. It uses a local sentence-embedding model to compare job requirements with CV evidence by meaning, so relevant experience can match even when the wording differs. It reports each requirement as met, partially met, or not evidenced. When the weighted semantic estimate is **greater than 80%**, it also suggests truthful ways to tailor the CV.

Each must-have requirement has twice the weight of other requirements. Clear evidence receives full credit, partial evidence half credit, and requirements without supporting evidence no credit. Semantic similarity is cross-checked against the requirement's domain so generic collaboration language cannot stand in for software or infrastructure experience. A higher degree can satisfy a lower degree-level requirement, but education, job titles, and section headings are not used as evidence of work experience. For software-development requirements with a stated duration, the app can infer total tenure from date ranges in the CV's Experience section; overlapping roles count once, and education dates are excluded. Other duration requirements need evidence that directly supports the required duration. Employer boilerplate, including equal-opportunity statements, is excluded. Repeated mentions do not increase the score. The result is an estimate based on the clarity and content of the documents, not a prediction of interview or hiring outcomes. Scanned PDFs without selectable text need OCR before upload.

## Run locally

1. Use Python 3.10 or later.
2. Create and activate a virtual environment.
3. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Start the app:

   ```powershell
   streamlit run app.py
   ```

The app runs locally. Job-page URLs must be publicly accessible and return HTML or plain text; private-network addresses are blocked.

The semantic model runs on the local machine. On first analysis, the app downloads the model from Hugging Face; later runs reuse the cached copy. CV and job-description text are not sent to an AI API.

## Run tests

```powershell
python -m unittest discover -s tests
```
