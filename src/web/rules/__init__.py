"""
Domain-specific rules for processing web server responses.
"""

from typing import Protocol
from pathlib import Path
import importlib.util
import sys


class Rule(Protocol):
    """
    Protocol for domain-specific rules.
    Rules can be classes or modules with match/process functions.
    """
    
    def match(self, url: str) -> bool:
        """
        Check if this rule should be applied to the given URL.
        
        Args:
            url: The URL to check
            
        Returns:
            True if this rule should process the URL, False otherwise
        """
        ...
    
    def process(
        self, 
        content: str, 
        custom_names: list[str], 
        custom_ids: list[str], 
        replace_mode: str
    ) -> str:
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
        ...


class RuleWrapper:
    """Wrapper for rule modules that define match/process functions."""
    
    def __init__(self, module):
        self.module = module
    
    def match(self, url: str) -> bool:
        return self.module.match(url)
    
    def process(
        self, 
        content: str, 
        custom_names: list[str], 
        custom_ids: list[str], 
        replace_mode: str
    ) -> str:
        return self.module.process(content, custom_names, custom_ids, replace_mode)


def load_all_rules(rules_dir: Path) -> list[Rule]:
    """
    Load all rule files from the rules directory.
    
    Args:
        rules_dir: Directory containing rule files
        
    Returns:
        List of Rule instances (classes or wrappers)
    """
    rules: list[Rule] = []
    
    if not rules_dir.exists():
        return rules
    
    # Add package root to sys.path so rules can import from src
    package_root = rules_dir.parent.parent.parent
    package_root_str = str(package_root)
    if package_root_str not in sys.path:
        sys.path.insert(0, package_root_str)
    
    for rule_file in rules_dir.glob("*.py"):
        if rule_file.name == "__init__.py":
            continue
        
        try:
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
                if isinstance(rule_class, type):
                    rules.append(rule_class())
            # Look for match/process functions
            elif hasattr(module, 'process') and hasattr(module, 'match'):
                rules.append(RuleWrapper(module))
        
        except Exception as e:
            print(f"Warning: Could not load rule from {rule_file.name}: {e}")
    
    return rules


def find_matching_rule(url: str, rules: list[Rule]) -> Rule | None:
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
