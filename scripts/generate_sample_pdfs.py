"""Generate official-style sample university PDF and TXT documents for demonstration."""

from pathlib import Path

import pymupdf

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "data" / "sample_docs"


def _create_pdf(output_path: Path, title: str, pages_content: list[str]) -> None:
    doc = pymupdf.open()
    for page_idx, body in enumerate(pages_content, start=1):
        page = doc.new_page(width=595, height=842)  # A4
        header = f"{title}  |  Page {page_idx}\n" + ("=" * 62) + "\n\n"
        rect = pymupdf.Rect(50, 50, 545, 792)
        page.insert_textbox(
            rect,
            header + body,
            fontsize=11,
            fontname="helv",
            align=pymupdf.TEXT_ALIGN_LEFT,
        )
    doc.save(output_path)
    doc.close()


def generate_all_samples() -> list[Path]:
    """Create sample PDF and TXT files inside data/sample_docs/."""
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    reg_pdf = SAMPLE_DIR / "academic_regulations_2026.pdf"
    _create_pdf(
        reg_pdf,
        "OFFICIAL UNDERGRADUATE ACADEMIC REGULATIONS (2026)",
        [
            (
                "SECTION 1: ATTENDANCE AND CLASS PARTICIPATION\n\n"
                "1.1 Minimum Attendance Requirement:\n"
                "All undergraduate students must maintain a minimum attendance of 75% in lectures, "
                "tutorials, and laboratory sessions for every registered course. Students whose "
                "attendance falls below 75% without an approved medical or emergency exemption "
                "will be barred from sitting for the final examination of that course.\n\n"
                "1.2 Medical Exemption Procedure:\n"
                "Medical certificates must be submitted to the Office of the Registrar within 5 "
                "working days of returning to campus. Approved medical leave may grant up to a "
                "10% attendance waiver (reducing the threshold to 65% in documented cases).\n\n"
                "SECTION 2: COURSE REGISTRATION AND CREDIT HOURS\n\n"
                "2.1 Standard Semester Load:\n"
                "A full-time undergraduate student normally registers for 15 to 18 credit hours "
                "per regular semester. Students on the Dean's Honor List (CGPA >= 3.50) may "
                "apply for up to 21 credit hours with Advisor approval. The add/drop period closes "
                "at the end of Week 2 of each semester."
            ),
            (
                "SECTION 3: GRADING SCALE AND EXAMINATIONS\n\n"
                "3.1 Official Grading Scale:\n"
                "- A  (90% - 100%): 4.00 Grade Points (Excellent)\n"
                "- A- (85% - 89%):  3.70 Grade Points\n"
                "- B+ (80% - 84%):  3.30 Grade Points\n"
                "- B  (75% - 79%):  3.00 Grade Points (Good)\n"
                "- C+ (70% - 74%):  2.50 Grade Points\n"
                "- C  (65% - 69%):  2.00 Grade Points (Satisfactory)\n"
                "- D  (55% - 64%):  1.00 Grade Point (Minimum Passing Grade)\n"
                "- F  (Below 55%):  0.00 Grade Points (Fail)\n\n"
                "3.2 Academic Standing & Probation:\n"
                "Students must maintain a minimum Cumulative GPA (CGPA) of 2.00 to remain in "
                "good academic standing. A student whose CGPA drops below 2.00 is placed on "
                "Academic Probation for one semester. Two consecutive semesters on probation "
                "may result in academic dismissal unless appealed to the Academic Council.\n\n"
                "3.3 Makeup Examinations:\n"
                "Makeup midterm or final examinations are strictly granted for documented medical "
                "hospitalization or bereavement, provided a formal request is filed within 72 hours."
            ),
        ],
    )
    created.append(reg_pdf)

    schol_pdf = SAMPLE_DIR / "scholarships_and_tuition_policy.pdf"
    _create_pdf(
        schol_pdf,
        "TUITION FEES, INSTALLMENTS & SCHOLARSHIP HANDBOOK",
        [
            (
                "SECTION 1: MERIT-BASED SCHOLARSHIPS\n\n"
                "1.1 Dean's Merit Scholarship:\n"
                "Continuing undergraduate students who achieve a semester GPA of 3.75 or higher "
                "while carrying at least 15 credit hours are eligible for a 50% tuition fee waiver "
                "for the following semester. Students with a GPA of 3.50 to 3.74 qualify for a "
                "25% Merit Tuition Waiver.\n\n"
                "1.2 Entrance Excellence Scholarship:\n"
                "Newly admitted students scoring 90% or above in high school board examinations "
                "receive an automatic 40% first-year tuition scholarship.\n\n"
                "SECTION 2: NEED-BASED FINANCIAL AID\n\n"
                "2.1 Financial Assistance Grant:\n"
                "The Office of Financial Aid awards need-based grants covering 30% to 75% of "
                "tuition fees. Applications must be submitted online by September 15 for the Fall "
                "semester and February 10 for the Spring semester, accompanied by household income "
                "verification documents."
            ),
            (
                "SECTION 3: TUITION PAYMENT AND INSTALLMENT PLAN\n\n"
                "3.1 Payment Deadlines:\n"
                "Full semester tuition is due 10 days prior to the first day of classes. Late "
                "payments incur a flat administrative fee of $50 after Week 1.\n\n"
                "3.2 Three-Installment Plan:\n"
                "Students may enroll in the University Installment Plan: 40% due before classes "
                "begin, 30% due by Week 5, and the final 30% due by Week 10. Failure to settle the "
                "final installment places a registration hold on final exam admit cards.\n\n"
                "3.3 Tuition Refund Policy:\n"
                "Students officially withdrawing during Week 1 receive a 100% tuition refund. "
                "Withdrawals during Week 2 receive a 75% refund, and Week 3 withdrawals receive "
                "a 50% refund. No refunds are issued after the third week of classes."
            ),
        ],
    )
    created.append(schol_pdf)

    campus_txt = SAMPLE_DIR / "campus_services_guide.txt"
    campus_txt.write_text(
        (
            "UNIVERSITY CAMPUS SERVICES & STUDENT SUPPORT DIRECTORY\n"
            "======================================================\n\n"
            "1. Central University Library:\n"
            "- Regular Hours: Monday to Friday 8:00 AM - 10:00 PM; Saturday 9:00 AM - 6:00 PM.\n"
            "- Extended Exam Weeks: Open 24 hours with a valid Student ID card.\n"
            "- Borrowing Limit: Undergraduate students may borrow up to 6 books for 14 days.\n"
            "- Digital Access: IEEE Xplore, SpringerLink, and ACM Digital Library are available "
            "on campus Wi-Fi and via the university VPN.\n\n"
            "2. IT Helpdesk & Student Portal Support:\n"
            "- Location: Innovation Building, Ground Floor, Room G-12.\n"
            "- Email: ithelpdesk@university.edu | Phone Ext: 4400.\n"
            "- Services: University email password resets, campus Eduroam Wi-Fi setup, and "
            "software licensing (Microsoft 365, MATLAB, JetBrains).\n\n"
            "3. Campus Health & Wellness Clinic:\n"
            "- Location: Student Union Annex, Wing B.\n"
            "- Hours: Monday to Friday 8:30 AM - 5:00 PM (24/7 emergency nurse line ext. 9110).\n"
            "- Free primary consultations and confidential academic counseling are included in "
            "the Student Services fee.\n\n"
            "4. Campus Shuttle Service:\n"
            "- Operates every 20 minutes between North Hostel Gate, Main Academic Quadrangle, "
            "Engineering Complex, and City Metro Station from 7:00 AM to 9:30 PM on weekdays.\n"
        ),
        encoding="utf-8",
    )
    created.append(campus_txt)
    return created


if __name__ == "__main__":
    files = generate_all_samples()
    for f in files:
        print(f"Generated sample document: {f}")
