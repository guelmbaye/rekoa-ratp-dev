// Gate 0: vocabulary, not a frontend or authorization implementation.
export type TruthState = 'TRUE' | 'FALSE' | 'UNKNOWN' | 'CONFLICT';
export type DecisionIssue = 'APPLICABLE' | 'NEED_EVIDENCE' | 'BLOCKED' | 'ESCALATE';
export type AssertionType = 'REPORTED' | 'EXTRACTED' | 'CONFIRMED' | 'HYPOTHESIS' | 'APPROVED_KNOWLEDGE' | 'OUTCOME_EVIDENCE';
export type SourceRef = { document_id: string; version_id: string; section: string };
export type RevisionContext = { revision: number; corpus_version: string; policy_version: string; entitlement_revision: number; asset_revision: number };
