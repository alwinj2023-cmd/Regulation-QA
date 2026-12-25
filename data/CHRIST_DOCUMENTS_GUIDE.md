# CHRIST (Deemed to be University) — Document Acquisition Guide

Target: **School of Engineering and Technology (SOET) — BTech 2027 Batch (2023–2027 Admission)**

To strictly satisfy the data source requirement without synthetic, VTU, AICTE, or external university documents, obtain the following official PDF documents directly from CHRIST University portals:

---

## 1. Primary Documents Required for BTech 2027 Batch

### A. BTech Programme Regulations & Curriculum (Highest Priority)
- **Document Title**: *BTech Programme Curriculum & Regulations (Admission Batch 2023–2027)*
- **Issuing Authority**: School of Engineering and Technology / Academic Council
- **Where to obtain**:
  - Department Portal / KP (Knowledge Pro) Student Portal
  - CHRIST University Official Website: `https://christuniversity.in` under School of Engineering and Technology (SOET) -> Syllabus & Regulations.
  - Department Office / Academic Coordinator.
- **Save to**: `data/regulations/CHRIST_SOET_BTech_Regulations_2023_27.pdf`
- **Metadata**:
  - Category: `btech_regulation`
  - Applicable Batch: `2027 Batch (2023-2027)`
  - Academic Year: `2023-24`

### B. General Student Handbook
- **Document Title**: *CHRIST (Deemed to be University) Student Handbook 2023–24* (or subsequent academic years)
- **Issuing Authority**: Office of the Registrar / Student Affairs
- **Where to obtain**:
  - KP (Knowledge Pro) Portal under Handbooks / Downloads.
  - Official CHRIST University Website -> Student Life / Student Handbook.
- **Save to**: `data/regulations/CHRIST_Student_Handbook_2023_24.pdf`
- **Metadata**:
  - Category: `student_handbook`
  - Applicable Batch: `All / 2027 Batch`
  - Precedence Note: BTech regulations take precedence on promotion/backlog rules over general university sections.

### C. Office of Examinations Regulations
- **Document Title**: *CHRIST University Examination & Evaluation Manual / Assessment Rules*
- **Issuing Authority**: Office of the Controller of Examinations (COE)
- **Where to obtain**:
  - Office of Examinations Section on KP Portal / Official website.
- **Save to**: `data/regulations/CHRIST_COE_Examination_Regulations.pdf`
- **Metadata**:
  - Category: `exam_rules`
  - Applicable Batch: `2027 Batch`

### D. Academic Circulars & Notifications
- **Document Title**: Specific circulars regarding supplementary exams, attendance condonation, or curriculum adjustments.
- **Issuing Authority**: Registrar / Controller of Examinations (COE)
- **Save to**: `data/circulars/`
- **Metadata**:
  - Category: `circular`

---

## 2. Ingestion Steps in the Application

1. Place the official PDFs in the `data/` subfolders or upload them directly via the Streamlit web interface (`streamlit run app.py`).
2. In the upload sidebar:
   - Enter the exact official title.
   - Select the Document Category (`BTech Programme Regulations`, `General University Student Handbook`, `Office of Examinations Rules`, or `Official Circular`).
   - Confirm the Applicable Batch (`2027 Batch (2023-2027)`).
   - Set Verification Status to `Verified Official` (or `Needs Verification` if ambiguous).
3. Click **"Index Official Document"**.
