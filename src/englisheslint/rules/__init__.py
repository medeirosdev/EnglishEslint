"""Rule registry for EnglishEslint."""

from __future__ import annotations

from englisheslint.rules.base import BaseRule
from englisheslint.rules.code_grounding import CodeGroundingRule
from englisheslint.rules.latex_rules import (
    BoldLeadListRule,
    ExcessiveBulletListsRule,
    LatexTypographyHygieneRule,
    UngroundedCitationRule,
)
from englisheslint.rules.lexical import (
    AcademicRegisterRule,
    AIClicheRule,
    AIOpeningRule,
    CustomBanlistRule,
    EmptyIntensifierRule,
    InflatedVocabRule,
    OverusedPhrasingRule,
    WeakHedgeRule,
    ZombieNounRule,
)
from englisheslint.rules.readability import (
    ClauseOverloadRule,
    LongSentenceRule,
    LowBurstinessRule,
    ParentheticalOverloadRule,
    ReadabilityCeilingRule,
    SemicolonChainingRule,
    StatDumpingRule,
    WallOfTextRule,
)
from englisheslint.rules.reference_rules import (
    MissingBibEntryRule,
    UncitedFloatRule,
    UndefinedAcronymRule,
    UndefinedReferenceRule,
)
from englisheslint.rules.section_rules import (
    AbstractConclusionEchoRule,
    AbstractDisciplineRule,
)
from englisheslint.rules.structural import (
    EmDashOveruseRule,
    EmptyTriadRule,
    FormulaicConclusionRule,
    FormulaicContrastRule,
    MechanicalTransitionRule,
    PassiveClusterRule,
)

ALL_RULES: tuple[BaseRule, ...] = (
    # Lexical & AI Slop
    CustomBanlistRule(),
    AIClicheRule(),
    AIOpeningRule(),
    WeakHedgeRule(),
    ZombieNounRule(),
    InflatedVocabRule(),
    EmptyIntensifierRule(),
    OverusedPhrasingRule(),
    AcademicRegisterRule(),
    UndefinedAcronymRule(),
    # Structural AI Patterns
    FormulaicContrastRule(),
    EmptyTriadRule(),
    EmDashOveruseRule(),
    MechanicalTransitionRule(),
    PassiveClusterRule(),
    FormulaicConclusionRule(),
    # Readability & Human Rhythm
    LongSentenceRule(),
    LowBurstinessRule(),
    WallOfTextRule(),
    ReadabilityCeilingRule(),
    ClauseOverloadRule(),
    SemicolonChainingRule(),
    ParentheticalOverloadRule(),
    StatDumpingRule(),
    # LaTeX & Academic Hygiene
    BoldLeadListRule(),
    ExcessiveBulletListsRule(),
    UngroundedCitationRule(),
    LatexTypographyHygieneRule(),
    UndefinedReferenceRule(),
    UncitedFloatRule(),
    MissingBibEntryRule(),
    # Section-Aware Rules
    AbstractDisciplineRule(),
    AbstractConclusionEchoRule(),
    # Code Grounding
    CodeGroundingRule(),
)

RULES_BY_ID: dict[str, BaseRule] = {rule.meta.id: rule for rule in ALL_RULES}

__all__ = ["ALL_RULES", "RULES_BY_ID", "BaseRule"]
