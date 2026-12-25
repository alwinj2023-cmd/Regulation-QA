from typing import List, Dict, Any


class ConflictDetector:
    """
    CHRIST (Deemed to be University) Specific Conflict & Hierarchy Engine.
    
    Hierarchy Rules for SOET (School of Engineering and Technology):
    1. Programme-Specific BTech Regulations (e.g. BTech Course Curriculum & Structure)
       strictly supersede general University Student Handbooks on promotion criteria,
       credit structure, and department prerequisites.
    2. Official Academic Circulars issued by the Controller of Examinations (COE) or Registrar
       supersede earlier regulations on specific assessment/exam dates or temporary relaxations.
    3. If there is a contradiction between a general handbook rule and a BTech regulation,
       the system flags that BTech regulations take precedence, or requests verification if unclear.
    """

    def __init__(self):
        pass

    def check_for_conflicts(self, chunks: List[Dict[str, Any]], target_batch: str = "2027") -> List[Dict[str, Any]]:
        flags = []
        doc_types = {chunk.get("doc_type") for chunk in chunks if chunk.get("doc_type")}
        batches = {chunk.get("applicable_batch") for chunk in chunks if chunk.get("applicable_batch")}

        # 1. Batch mismatch warning
        if batches:
            for b in batches:
                if b and target_batch not in str(b) and "All" not in str(b):
                    flags.append({
                        "type": "Batch Applicability Notice",
                        "severity": "Warning",
                        "message": (
                            f"One or more retrieved clauses originate from a document designated for '{b}'. "
                            f"Please verify if this rule applies to the {target_batch} Batch."
                        )
                    })
                    break

        # 2. General Handbook vs BTech Programme Regulation Precedence
        if "student_handbook" in doc_types and "btech_regulation" in doc_types:
            flags.append({
                "type": "Document Hierarchy Applied",
                "severity": "Info",
                "message": (
                    "Both the General CHRIST University Student Handbook and BTech Programme Regulations were retrieved. "
                    "Rule: Programme-specific BTech regulations (School of Engineering and Technology) take precedence over general handbook rules."
                )
            })

        # 3. Circular Notice
        if "circular" in doc_types:
            flags.append({
                "type": "Circular Revision Notice",
                "severity": "Info",
                "message": (
                    "A circular notification is present among the retrieved sources. "
                    "Circulars issued by the Registrar or Controller of Examinations may introduce specific amendments or notifications."
                )
            })

        return flags
