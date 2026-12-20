"""Basic output hygiene checks; these do not prove factual correctness."""
import re


def verify_output(prompt:str,output:str)->dict:
 issues=[]
 if not output.strip(): issues.append("empty_output")
 if 0<len(output.strip())<12: issues.append("suspiciously_short_output")
 if re.search(r"\b(?:TODO|lorem ipsum|as an AI language model)\b",output,re.IGNORECASE): issues.append("placeholder_or_boilerplate")
 verdict="failed" if not output.strip() else ("needs_review" if issues else "passed_basic_checks")
 return {"verdict":verdict,"issues":issues,"note":"Structural checks only; factual correctness is not established."}
