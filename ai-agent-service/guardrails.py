import re
import logging
from typing import Tuple, Optional, Dict
from enum import Enum

logger = logging.getLogger(__name__)

class GuardrailLevel(Enum):
    WARN = "warn"
    BLOCK = "block"

class OutputGuardrails:
    def __init__(self, 
                 max_length: int = 5000,
                 min_length: int = 20,
                 guardrail_level: str = "warn"):
        self.max_length = max_length
        self.min_length = min_length
        self.guardrail_level = GuardrailLevel(guardrail_level)

    def validate_length(self, text: str) -> Tuple[bool, Optional[str]]:
        if len(text) < self.min_length:
            msg = f"Response too short: {len(text)} < {self.min_length} chars"
            return False, msg
        if len(text) > self.max_length:
            msg = f"Response exceeds max length: {len(text)} > {self.max_length} chars"
            return False, msg
        return True, None

    def validate_completeness(self, text: str) -> Tuple[bool, Optional[str]]:
        incomplete_patterns = [
            r'\.\.\.\s*$',
            r'[a-zA-Z0-9]\s*$',
            r'\[TRUNCATED\]',
            r'\[INCOMPLETE\]',
            r'To be continued',
        ]
        
        for pattern in incomplete_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                msg = f"Response appears incomplete or truncated"
                return False, msg
        
        return True, None

    def validate_format(self, text: str) -> Tuple[bool, Optional[str]]:
        opening_brackets = text.count('[')
        closing_brackets = text.count(']')
        
        if opening_brackets != closing_brackets:
            msg = f"Unbalanced brackets detected: [{opening_brackets} vs ]{closing_brackets}"
            return False, msg
        
        opening_parens = text.count('(')
        closing_parens = text.count(')')
        if opening_parens != closing_parens:
            msg = f"Unbalanced parentheses: ({opening_parens} vs ){closing_parens}"
            return False, msg
        
        return True, None

    def validate_content_safety(self, text: str) -> Tuple[bool, Optional[str]]:
        harmful_patterns = [
            r'(?i)(error|failed|exception|traceback)',
            r'(?i)(sql injection|xss|malicious)',
        ]
        
        for pattern in harmful_patterns:
            matches = re.findall(pattern, text)
            if matches and text.count(matches[0]) > 5:
                msg = f"Suspicious pattern detected: {matches[0]}"
                return False, msg
        
        return True, None

    def validate_coherence(self, question: str, answer: str) -> Tuple[bool, Optional[str]]:
        question_words = set(question.lower().split())
        answer_words = set(answer.lower().split())
        
        common_words = {'the', 'is', 'a', 'an', 'and', 'or', 'to', 'of', 'in', 'for', 'at', 'by', 'on', 'with', 'from', 'as', 'be', 'are', 'was', 'were'}
        
        question_keywords = [w for w in question_words if len(w) > 3 and w not in common_words]
        
        if question_keywords:
            overlap = sum(1 for kw in question_keywords if any(kw in w or w in kw for w in answer_words))
            overlap_ratio = overlap / len(question_keywords) if question_keywords else 0
            
            if overlap_ratio < 0.2:
                msg = f"Answer may not address the question properly (overlap: {overlap_ratio:.1%})"
                return False, msg
        
        return True, None

    def validate_response(self, 
                         question: str, 
                         response: str) -> Dict[str, any]:
        checks = {
            "length": self.validate_length(response),
            "completeness": self.validate_completeness(response),
            "format": self.validate_format(response),
            "safety": self.validate_content_safety(response),
            "coherence": self.validate_coherence(question, response),
        }
        
        failed_checks = [k for k, (passed, _) in checks.items() if not passed]
        warnings = [checks[k][1] for k in failed_checks if checks[k][1]]
        
        result = {
            "passed": len(failed_checks) == 0,
            "checks": checks,
            "warnings": warnings,
            "failed_checks": failed_checks
        }
        
        if result["warnings"]:
            for warning in result["warnings"]:
                logger.warning(f"Guardrail check failed: {warning}")
        
        return result

    def should_block(self, validation_result: Dict) -> bool:
        if self.guardrail_level == GuardrailLevel.BLOCK:
            return not validation_result["passed"]
        return False
