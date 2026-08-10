import json
import os
from datetime import datetime
from typing import Dict, Any, Optional
from backend.memory import Database

# Imports for PDF generation
import markdown
from xhtml2pdf import pisa


class HealthReportGenerator:
    """
    Generates comprehensive Health Report Cards from PostgreSQL history 
    with built-in PDF export and deterministic medical safety checks.
    """

    def __init__(self, output_dir: str = "generated_reports"):
        self.db = Database()
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def generate_report(self, session_id: str) -> Dict[str, Any]:
        """
        Generate, save to DB, and export a Health Report Card (Markdown + PDF) for session_id.
        """
        # 1. Fetch User Info
        user_info = self.db.get_user_by_session(session_id) or {
            "name": "Patient",
            "age": "Unknown",
            "gender": "Male",
            "id": None,
        }

        user_id = user_info.get("id")
        user_name = user_info.get("name", "Patient")
        age = user_info.get("age", "Unknown")
        gender = str(user_info.get("gender", "Male")).strip().capitalize()

        # 2. Fetch Patient State & Messages
        raw_state = self.db.get_patient_state(session_id) or {}
        messages = self.db.get_messages(session_id) or []

        if isinstance(raw_state, str):
            try:
                medical_state = json.loads(raw_state)
            except Exception:
                medical_state = {}
        else:
            medical_state = raw_state

        chief_complaint = medical_state.get("chief_complaint")
        symptoms = medical_state.get("symptoms", [])
        risk_factors = medical_state.get("risk_factors", {})
        vitals = medical_state.get("vitals", {})
        medications = medical_state.get("current_medications", [])
        allergies = medical_state.get("allergies", [])

        # 3. Extract chief complaint if missing
        if not chief_complaint:
            for speaker, agent_name, msg_text, _ in messages:
                if speaker == "user":
                    msg_lower = msg_text.lower()
                    if "chest pain" in msg_lower:
                        chief_complaint = "Chest Pain / Tightness"
                        if "chest pain" not in [s.lower() for s in symptoms]:
                            symptoms.append("Chest Pain")
                        break
                    elif "shortness of breath" in msg_lower or "breath" in msg_lower:
                        chief_complaint = "Shortness of Breath"
                        if "Shortness of Breath" not in symptoms:
                            symptoms.append("Shortness of Breath")
                        break

        if not chief_complaint:
            chief_complaint = "General Medical Inquiry / Symptom Assessment"

        # 4. Determine Emergency Status
        is_emergency = False
        emergency_reasons = []
        for s in symptoms:
            if any(term in s.lower() for term in ["chest pain", "shortness of breath", "fainting", "severe bleeding"]):
                is_emergency = True
                emergency_reasons.append(s)

        # 5. Build AI Insights & Deterministic Cures
        gender_insights = self._get_gender_specific_insights(gender, age, symptoms, chief_complaint, risk_factors)

        specialist_responses = []
        for speaker, agent_name, msg_text, _ in messages:
            if speaker == "assistant" and msg_text:
                specialist_responses.append(f"**[{agent_name.upper()} AGENT]**: {msg_text}")

        ai_summary = "\n\n".join(specialist_responses) if specialist_responses else "Standard healthcare guidance provided."

        cures = self._generate_cures_and_recommendations(
            chief_complaint=chief_complaint, 
            symptoms=symptoms, 
            gender=gender,
            age=age,
            allergies=allergies,
            current_medications=medications
        )

        # 6. Build Markdown
        report_md = self._build_report_markdown(
            user_name=user_name,
            age=age,
            gender=gender,
            chief_complaint=chief_complaint,
            symptoms=symptoms,
            vitals=vitals,
            medications=medications,
            allergies=allergies,
            gender_insights=gender_insights,
            ai_summary=ai_summary,
            cures=cures,
            is_emergency=is_emergency,
            emergency_reasons=emergency_reasons,
        )

        report_data = {
            "patient_info": {"name": user_name, "age": age, "gender": gender},
            "chief_complaint": chief_complaint,
            "symptoms": symptoms,
            "vitals": vitals,
            "risk_factors": risk_factors,
            "gender_insights": gender_insights,
            "cures": cures,
            "is_emergency": is_emergency,
            "generated_at": datetime.now().isoformat(),
        }

        # 7. Save to Postgres
        if user_id:
            self.db.save_health_report(
                session_id=session_id,
                user_id=user_id,
                gender=gender,
                report_data=report_data,
                report_markdown=report_md,
            )

        # 8. Export PDF
        clean_name = "".join(c for c in user_name if c.isalnum() or c in (" ", "_")).rstrip().replace(" ", "_")
        pdf_filename = f"Medical_Report_{clean_name}_{session_id[:8]}.pdf"
        pdf_path = os.path.join(self.output_dir, pdf_filename)
        pdf_success = self.export_to_pdf(report_md, pdf_path)

        return {
            "session_id": session_id,
            "user_id": user_id,
            "gender": gender,
            "report_data": report_data,
            "report_markdown": report_md,
            "pdf_path": os.path.abspath(pdf_path) if pdf_success else None,
        }

    def export_to_pdf(self, report_md: str, output_filepath: str) -> bool:
        """Converts Markdown report to a clinical, prescription-styled PDF document."""
        try:
            html_content = markdown.markdown(report_md, extensions=["tables", "fenced_code", "nl2br"])
            styled_html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <style>
                    @page {{ size: letter portrait; margin: 1.5cm; }}
                    body {{ font-family: 'Helvetica', 'Arial', sans-serif; color: #1a202c; font-size: 10pt; line-height: 1.5; }}
                    h1 {{ color: #0d9488; font-size: 18pt; text-align: center; border-bottom: 2px solid #0d9488; padding-bottom: 5px; margin-bottom: 15px; }}
                    h2 {{ color: #0f766e; font-size: 12pt; border-bottom: 1px solid #cbd5e1; padding-bottom: 3px; margin-top: 15px; }}
                    h3 {{ color: #334155; font-size: 10.5pt; margin-top: 10px; }}
                    table {{ width: 100%; border-collapse: collapse; margin-top: 10px; margin-bottom: 15px; }}
                    th, td {{ border: 1px solid #cbd5e1; padding: 6px 8px; text-align: left; font-size: 9.5pt; }}
                    th {{ background-color: #f1f5f9; color: #0f766e; font-weight: bold; }}
                    blockquote {{ background-color: #fef2f2; border-left: 4px solid #ef4444; color: #991b1b; padding: 8px 12px; margin: 10px 0; font-size: 9.5pt; }}
                    ul {{ margin-top: 4px; margin-bottom: 8px; padding-left: 18px; }}
                    li {{ margin-bottom: 3px; }}
                    hr {{ border: 0; border-top: 1px solid #e2e8f0; margin: 15px 0; }}
                </style>
            </head>
            <body>{html_content}</body>
            </html>
            """
            with open(output_filepath, "wb") as f:
                pisa_status = pisa.CreatePDF(styled_html, dest=f)
            return not pisa_status.err
        except Exception as e:
            print(f"PDF Generation Exception: {e}")
            return False

    def _get_gender_specific_insights(self, gender: str, age: Any, symptoms: list, chief_complaint: str, risk_factors: dict) -> Dict[str, Any]:
        insights = {}
        g_upper = gender.upper()
        if "MALE" in g_upper and "FEMALE" not in g_upper:
            insights["title"] = "Men's Health Risk Assessment"
            insights["cardiovascular_risk"] = "HIGH RISK: Men have a higher statistical baseline risk for early-onset CAD."
            insights["metabolic_lifestyle_flags"] = ["Monitor resting blood pressure and lipid profile.", "Men > 40 should obtain annual cardiac screening."]
            insights["red_flags"] = ["Crushing chest pressure.", "Sudden onset shortness of breath during mild exertion."]
        elif "FEMALE" in g_upper:
            insights["title"] = "Women's Health Risk Assessment"
            insights["cardiovascular_risk"] = "SPECIAL NOTE: Women often experience non-traditional cardiac symptoms like fatigue or jaw pressure."
            insights["metabolic_lifestyle_flags"] = ["Monitor microvascular angina flags.", "Routine screening: Mammograms and bone density."]
            insights["red_flags"] = ["Atypical chest discomfort combined with unexplained fatigue.", "Shortness of breath with or without chest pain."]
        else:
            insights["title"] = "General Health Risk Assessment"
            insights["cardiovascular_risk"] = "Cardiovascular risks evaluated based on reported symptoms and vitals."
            insights["metabolic_lifestyle_flags"] = ["Maintain balanced nutrition, regular exercise, and stress management."]
            insights["red_flags"] = ["Chest pain, shortness of breath, or severe pain."]
        return insights

    def _generate_cures_and_recommendations(self, chief_complaint: str, symptoms: list, gender: str, age: Any, allergies: list, current_medications: list) -> Dict[str, Any]:
        symptom_str = " ".join(symptoms).lower() + " " + chief_complaint.lower()
        allergies_lower = [str(a).lower() for a in allergies]
        meds_lower = [str(m).lower() for m in current_medications]

        cures = {
            "immediate_actions": [],
            "medication_notes": [],
            "lifestyle_cures": [],
            "safety_warnings": [], 
            "doctor_consultation": "Consult a board-certified physician for definitive diagnosis.",
        }

        # 1. CARDIAC PROTOCOL WITH CONTRAINDICATION CHECKS
        if "chest pain" in symptom_str or "heart" in symptom_str:
            cures["immediate_actions"] = [
                "STOP all physical exertion immediately and sit or lie down in a comfortable upright position.",
                "If experiencing severe crushing chest pressure, call emergency services immediately.",
            ]

            # Drug-Allergy Check
            if any(term in allergy for allergy in allergies_lower for term in ["aspirin", "nsaid", "salicylate"]):
                cures["safety_warnings"].append("⚠️ ALLERGY ALERT: Patient has a documented Aspirin/NSAID allergy. DO NOT administer emergency Aspirin.")
            else:
                cures["medication_notes"].append("Aspirin (325mg chewable) may be advised by emergency responders if no allergy exists.")

            # Drug-Drug Interaction Check
            if any(term in med for med in meds_lower for term in ["sildenafil", "viagra", "tadalafil", "cialis", "pde5"]):
                cures["safety_warnings"].append("🚨 CRITICAL DRUG INTERACTION: Patient is taking PDE5 inhibitors. DO NOT administer Nitroglycerin due to severe risk of hypotension.")
            else:
                cures["medication_notes"].append("If prescribed Nitroglycerin, follow acute dosage instructions.")

            cures["lifestyle_cures"] = ["Adopt a cardioprotective diet.", "Eliminate tobacco intake."]
        else:
            cures["immediate_actions"] = ["Rest in a comfortable position and stay hydrated."]
            cures["medication_notes"] = ["Take medications strictly as prescribed."]
            cures["lifestyle_cures"] = ["Maintain adequate hydration and 7-8 hours of sleep."]

        # 2. GLOBAL DRUG-DRUG & ALLERGY SAFETY CHECKS
        if any(term in med for med in meds_lower for term in ["warfarin", "coumadin", "eliquis", "xarelto", "heparin"]):
            cures["safety_warnings"].append("⚠️ DRUG INTERACTION WARNING: Patient is on blood thinners. Avoid over-the-counter NSAIDs.")

        for allergy in allergies_lower:
            if any(term in allergy for term in ["penicillin", "amoxicillin", "ampicillin"]):
                cures["safety_warnings"].append(f"⚠️ ALLERGY FLAG ({allergy.title()}): Avoid Beta-lactam and Penicillin-class antibiotics.")
            elif "sulfa" in allergy or "sulfonamide" in allergy:
                cures["safety_warnings"].append(f"⚠️ ALLERGY FLAG ({allergy.title()}): Avoid Sulfonamide-containing medications.")

        return cures

    def _build_report_markdown(self, user_name: str, age: Any, gender: str, chief_complaint: str, symptoms: list, vitals: dict, medications: list, allergies: list, gender_insights: dict, ai_summary: str, cures: dict, is_emergency: bool, emergency_reasons: list) -> str:
        now_str = datetime.now().strftime("%B %d, %Y - %H:%M")
        badge = "🚨 EMERGENCY TRIAGE FLAG" if is_emergency else "✅ STABLE MEDICAL REPORT"

        symptoms_formatted = ", ".join(symptoms) if symptoms else "None reported"
        vitals_formatted = ", ".join([f"{k}: {v}" for k, v in vitals.items()]) if vitals else "Not recorded"
        meds_formatted = ", ".join(medications) if medications else "None reported"
        allergies_formatted = ", ".join(allergies) if allergies else "No known allergies"

        emergency_block = ""
        if is_emergency:
            emergency_block = f"\n> **CRITICAL HEALTH WARNING**: Reported symptoms ({', '.join(emergency_reasons)}) indicate a potential medical emergency!\n> Seek immediate emergency care."

        cures_safety = ""
        if cures.get("safety_warnings"):
            warnings_list = "\n".join([f"- {w}" for w in cures["safety_warnings"]])
            cures_safety = f"### ⚠️ CONTRAINDICATION & ALLERGY ALERTS\n{warnings_list}\n\n"

        cures_immediate = "\n".join([f"- {item}" for item in cures["immediate_actions"]])
        cures_meds = "\n".join([f"- {item}" for item in cures["medication_notes"]])
        cures_lifestyle = "\n".join([f"- {item}" for item in cures["lifestyle_cures"]])

        flags_list = "\n".join([f"- {flag}" for flag in gender_insights.get("metabolic_lifestyle_flags", [])])
        red_flags_list = "\n".join([f"- {rf}" for rf in gender_insights.get("red_flags", [])])

        return f"""# 🏥 PATIENT HEALTH REPORT CARD

**Status**: {badge}  
**Date**: {now_str}  

---

## 👤 PATIENT DEMOGRAPHICS & PROFILE

| Parameter | Patient Details |
| :--- | :--- |
| **Patient Name** | {user_name} |
| **Age** | {age} |
| **Gender** | {gender} |
| **Chief Complaint** | **{chief_complaint}** |
| **Reported Symptoms** | {symptoms_formatted} |
| **Recorded Vitals** | {vitals_formatted} |
| **Current Medications** | {meds_formatted} |
| **Allergies** | {allergies_formatted} |
{emergency_block}

---

## 🎯 {gender_insights.get('title', 'Gender Health Assessment').upper()} ({gender.upper()})

> {gender_insights.get('cardiovascular_risk')}

### Recommended Screening & Risk Factors
{flags_list}

### Red Flag Symptoms for {gender}
{red_flags_list}

---

## 💡 CURES & RECOMMENDED ACTIONS

{cures_safety}### 🚑 Immediate Self-Care Actions
{cures_immediate}

### 💊 Medication & Pharmacological Guidance
{cures_meds}

### 🥗 Long-Term Lifestyle & Wellness Cures
{cures_lifestyle}

---

## 🤖 SPECIALIST AI CONSULTATION FINDINGS

{ai_summary}

---

## ⚖️ MEDICAL DISCLAIMER
*This report is generated by an AI Healthcare Assistant for informational purposes only. It is NOT a substitute for professional medical advice, diagnosis, or treatment.*
"""