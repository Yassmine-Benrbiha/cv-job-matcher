import unittest

from app import _experience_months, compare_documents, tailoring_advice


class FakeModel:
    def __init__(self, vectors):
        self.vectors = vectors

    def encode(self, texts, **kwargs):
        return [self.vectors[text] for text in texts]


class MatchingTests(unittest.TestCase):
    def test_experience_months_merge_overlaps_and_ignore_education(self):
        cv = (
            "Experience\n"
            "Role A: Jan 2020 - Dec 2021\n"
            "Role B: 2021 - 2022\n"
            "Education\n"
            "Jan 2015 - Dec 2019"
        )

        self.assertEqual(_experience_months(cv), 36)

    def test_five_year_software_requirement_uses_experience_section_dates(self):
        requirement = "5 years of experience with software development in programming languages."
        title = "Software Engineer"
        dates = "2018-2022"
        evidence = "Developed applications using Python and Java."
        model = FakeModel({
            requirement: [1.0, 0.0],
            title: [0.0, 1.0],
            dates: [0.0, 1.0],
            evidence: [0.9, 0.1],
        })

        result = compare_documents(
            f"Experience\n{title}\n{dates}\n{evidence}",
            "Minimum qualifications: " + requirement,
            model,
        )

        self.assertEqual(result["experience_months"], 60)
        self.assertEqual(result["requirements"][0]["status"], "Met")
        self.assertEqual(
            result["requirements"][0]["basis"],
            "Experience-section dates support at least 5 years of total tenure",
        )

    def test_semantically_equivalent_wording_matches_without_keyword_overlap(self):
        requirement = "Coordinate delivery across teams."
        evidence = "Led cross-functional initiatives from planning through launch."
        model = FakeModel({requirement: [1.0, 0.0], evidence: [0.9, 0.1]})

        result = compare_documents(evidence, requirement, model)

        self.assertEqual(result["score"], 100)
        self.assertEqual(result["requirements"][0]["status"], "Met")
        self.assertEqual(result["requirements"][0]["evidence"], evidence)

    def test_related_but_weaker_evidence_is_partially_credited(self):
        requirement = "Coordinate delivery across teams."
        evidence = "Led cross-functional initiatives from planning through launch."
        model = FakeModel({requirement: [1.0, 0.0], evidence: [0.35, 0.937]})

        result = compare_documents(evidence, requirement, model)

        self.assertEqual(result["requirements"][0]["status"], "Partially met")
        self.assertEqual(result["score"], 50)

    def test_required_requirements_are_weighted_twice_and_missing_is_not_claimed(self):
        requirement = "Coordinate delivery across teams."
        must_have = "Required: Hold a professional certification."
        evidence = "Led cross-functional initiatives from planning through launch."
        model = FakeModel({
            requirement: [1.0, 0.0],
            "Hold a professional certification.": [0.0, 1.0],
            evidence: [1.0, 0.0],
        })

        result = compare_documents(
            evidence,
            "Responsibilities:\n" + requirement + "\n" + must_have,
            model,
        )

        self.assertEqual(result["score"], 33)
        self.assertEqual(result["requirements"][1]["status"], "Not evidenced")
        self.assertEqual(result["requirements"][1]["evidence"], "")

    def test_scoring_uses_requirement_sections_not_company_boilerplate(self):
        cv = "Built cloud platforms for internal teams."
        job = (
            "Our company makes great products. "
            "Minimum qualifications: Deliver cloud solutions. "
            "Preferred qualifications: Mentor junior engineers. "
            "About the job: We are an innovative company. "
            "Responsibilities: Build cloud platforms for customers. "
            "We are committed to equal employment opportunity regardless of race. "
            "We also consider qualified applicants regardless of criminal histories."
        )
        model = FakeModel({
            "Deliver cloud solutions.": [1.0, 0.0],
            "Mentor junior engineers.": [0.0, 1.0],
            "Build cloud platforms for customers.": [1.0, 0.0],
            cv: [1.0, 0.0],
        })

        result = compare_documents(cv, job, model)

        self.assertEqual(
            [item["requirement"] for item in result["requirements"]],
            [
                "Deliver cloud solutions.",
                "Mentor junior engineers.",
                "Build cloud platforms for customers.",
            ],
        )
        self.assertEqual([item["weight"] for item in result["requirements"]], [2, 1, 1])
        self.assertEqual(result["score"], 75)
        self.assertFalse(
            any(
                phrase in item["requirement"].lower()
                for item in result["requirements"]
                for phrase in ("equal employment", "criminal histories")
            )
        )

    def test_higher_degree_satisfies_a_lower_degree_minimum(self):
        requirement = "Bachelor's degree or equivalent practical experience."
        evidence = "Master’s in Computer Science Engineering, National School, 2020."
        model = FakeModel({requirement: [1.0, 0.0], evidence: [0.0, 1.0]})

        result = compare_documents(
            evidence,
            "Minimum qualifications: " + requirement,
            model,
        )

        self.assertEqual(result["score"], 100)
        self.assertEqual(result["requirements"][0]["status"], "Met")
        self.assertEqual(result["requirements"][0]["evidence"], evidence)
        self.assertEqual(
            result["requirements"][0]["basis"],
            "Higher degree meets the stated minimum",
        )

    def test_education_statement_cannot_evidence_infrastructure_experience(self):
        requirement = "3 years of experience developing large-scale infrastructure."
        evidence = "Master’s in Computer Science Engineering, National School, 2020."
        model = FakeModel({requirement: [1.0, 0.0], evidence: [0.9, 0.1]})

        result = compare_documents(
            evidence,
            "Minimum qualifications: " + requirement,
            model,
        )

        self.assertEqual(result["requirements"][0]["status"], "Not evidenced")
        self.assertEqual(result["requirements"][0]["evidence"], "")

    def test_job_title_alone_cannot_evidence_a_specific_experience_requirement(self):
        requirement = "3 years of experience developing large-scale infrastructure."
        title = "Senior Software Engineer at Example Corp, 2022-2025."
        model = FakeModel({
            requirement: [1.0, 0.0],
            title: [0.9, 0.1],
            "Experience": [0.8, 0.2],
        })

        result = compare_documents(
            "Experience\n" + title,
            "Minimum qualifications: " + requirement,
            model,
        )

        self.assertEqual(result["requirements"][0]["status"], "Not evidenced")
        self.assertEqual(result["requirements"][0]["evidence"], "")

    def test_collaboration_is_not_evidence_of_infrastructure_experience(self):
        requirement = "3 years of experience developing large-scale infrastructure."
        evidence = "Led collaboration planning across several teams."
        model = FakeModel({requirement: [1.0, 0.0], evidence: [0.9, 0.1]})

        result = compare_documents(
            evidence,
            "Minimum qualifications: " + requirement,
            model,
        )

        self.assertEqual(result["requirements"][0]["status"], "Not evidenced")
        self.assertEqual(result["requirements"][0]["evidence"], "")

    def test_generic_collaboration_is_not_evidence_of_software_development(self):
        requirement = "5 years of experience with software development in programming languages."
        evidence = "Collaboration and stakeholder planning across teams."
        model = FakeModel({requirement: [1.0, 0.0], evidence: [0.9, 0.1]})

        result = compare_documents(
            evidence,
            "Minimum qualifications: " + requirement,
            model,
        )

        self.assertEqual(result["requirements"][0]["status"], "Not evidenced")
        self.assertEqual(result["requirements"][0]["evidence"], "")

    def test_dashboard_requirement_needs_dashboard_or_analytics_evidence(self):
        requirement = "Experience building dashboard solutions and infrastructure for centralizing data."
        unrelated = "Connected teams to improve the user experience."
        relevant = "Built analytics dashboards on cloud infrastructure."
        model = FakeModel({
            requirement: [1.0, 0.0],
            unrelated: [0.9, 0.1],
            relevant: [0.9, 0.1],
        })

        unrelated_result = compare_documents(
            unrelated,
            "Responsibilities: " + requirement,
            model,
        )
        relevant_result = compare_documents(
            relevant,
            "Responsibilities: " + requirement,
            model,
        )

        self.assertEqual(unrelated_result["requirements"][0]["status"], "Not evidenced")
        self.assertEqual(relevant_result["requirements"][0]["status"], "Met")

    def test_experience_duration_must_be_explicit_for_full_credit(self):
        requirement = "3 years of experience developing large-scale infrastructure."
        evidence = "Developed large-scale infrastructure systems."
        model = FakeModel({requirement: [1.0, 0.0], evidence: [0.9, 0.1]})

        result = compare_documents(
            evidence,
            "Minimum qualifications: " + requirement,
            model,
        )

        self.assertEqual(result["requirements"][0]["status"], "Partially met")
        self.assertEqual(
            result["requirements"][0]["basis"],
            "Relevant evidence found; required duration is not confirmed",
        )

    def test_explicit_sufficient_experience_duration_can_be_fully_met(self):
        requirement = "3 years of experience developing large-scale infrastructure."
        evidence = "Developed large-scale infrastructure systems for 4 years."
        model = FakeModel({requirement: [1.0, 0.0], evidence: [0.9, 0.1]})

        result = compare_documents(
            evidence,
            "Minimum qualifications: " + requirement,
            model,
        )

        self.assertEqual(result["requirements"][0]["status"], "Met")

    def test_repeated_requirement_does_not_inflate_score(self):
        requirement = "Coordinate delivery across teams."
        evidence = "Led cross-functional initiatives from planning through launch."
        model = FakeModel({requirement: [1.0, 0.0], evidence: [1.0, 0.0]})

        result = compare_documents(
            evidence,
            requirement + "\n" + requirement,
            model,
        )

        self.assertEqual(len(result["requirements"]), 1)
        self.assertEqual(result["score"], 100)

    def test_tailoring_advice_is_specific_and_truthful(self):
        advice = tailoring_advice(
            {
                "requirements": [
                    {"requirement": "Lead a distributed team.", "status": "Partially met"}
                ]
            }
        )

        self.assertIn("If accurate", advice[0])
        self.assertIn("Lead a distributed team.", advice[0])
        self.assertNotIn("..", advice[0])
        self.assertTrue(any("truthful" in item.lower() for item in advice))


if __name__ == "__main__":
    unittest.main()
