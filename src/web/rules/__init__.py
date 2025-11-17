"""
Domain-specific rules for processing web server responses.
"""

from typing import Optional, Dict, Any
from pathlib import Path
import importlib.util
import sys


class Rule:
    """
    Base class for domain-specific rules.
    """
    
    def match(self, url: str) -> bool:
        """
        Check if this rule should be applied to the given URL.
        
        Args:
            url: The URL to check
            
        Returns:
            True if this rule should process the URL, False otherwise
        """
        return False
    
    def process(self, content: str, custom_names: list[str], custom_ids: list[str], replace_mode: str) -> str:
        """
        Process content and inject custom names/IDs.
        
        Args:
            content: Original content
            custom_names: List of custom names to inject
            custom_ids: List of custom user IDs to inject
            replace_mode: How to handle injection (empty/prepend/append/inject)
            
        Returns:
            Processed content
        """
        return content


def load_all_rules(rules_dir: Path) -> list[Rule]:
    """
    Load all rule files from the rules directory.
    
    Args:
        rules_dir: Directory containing rule files
        
    Returns:
        List of Rule instances
    """
    rules = []
    
    if not rules_dir.exists():
        return rules
    
    # Find all Python files in rules directory
    for rule_file in rules_dir.glob("*.py"):
        # Skip __init__.py
        if rule_file.name == "__init__.py":
            continue
        
        try:
            # Load the module
            module_name = f"rule_{rule_file.stem}"
            spec = importlib.util.spec_from_file_location(module_name, rule_file)
            if spec is None or spec.loader is None:
                continue
            
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
            
            # Look for a Rule class
            if hasattr(module, 'Rule'):
                rule_class = module.Rule
                if isinstance(rule_class, type) and issubclass(rule_class, Rule):
                    rules.append(rule_class())
            elif hasattr(module, 'process') and hasattr(module, 'match'):
                # Create a wrapper rule
                class WrapperRule(Rule):
                    def match(self, url):
                        return module.match(url)
                    
                    def process(self, content, custom_names, custom_ids, replace_mode):
                        return module.process(content, custom_names, custom_ids, replace_mode)
                rules.append(WrapperRule())
        
        except Exception as e:
            print(f"Warning: Could not load rule from {rule_file.name}: {e}")
    
    return rules


def find_matching_rule(url: str, rules: list[Rule]) -> Optional[Rule]:
    """
    Find the first rule that matches the given URL.
    
    Args:
        url: URL to match
        rules: List of rules to check
        
    Returns:
        First matching Rule instance or None
    """
    for rule in rules:
        if rule.match(url):
            return rule
    return None
