# Capability: Procurement Agent

## ADDED Requirements

### Requirement: Canonical Agent Input and Output Types
The system SHALL define the procurement agent entrypoint to accept `PurchaseRequest`
(from `models.py`) and return `ProcurementRecommendation` (from `models.py`).

#### Scenario: Valid request returns structured recommendation
- GIVEN a valid `PurchaseRequest`
- WHEN the agent recommendation flow executes
- THEN the returned object validates as `ProcurementRecommendation`
- AND `decision` is one of `approve | deny | escalate`
- AND `rationale` is non-empty after whitespace trimming

#### Scenario: Invalid request payload is not silently accepted
- GIVEN a payload that fails `PurchaseRequest` validation
- WHEN recommendation flow is invoked
- THEN the flow does not produce a silent pass
- AND validation failure is surfaced or escalated via defined error path

### Requirement: Four Tool Usage Contract
The agent SHALL execute all four procurement tools for each recommendation flow:
`check_budget`, `check_vendor_duplication`, `check_policy_compliance`, and `assess_risk`.

#### Scenario: Four tools run exactly once for a valid request
- GIVEN a valid `PurchaseRequest`
- WHEN the recommendation flow runs
- THEN each of the four tools is invoked exactly once
- AND no tool is skipped because of early deny/escalate findings

#### Scenario: Tool adapters preserve model-centered orchestration
- GIVEN tool signatures with differing parameter shapes
- WHEN the agent calls tools
- THEN adapter logic maps `PurchaseRequest` fields to each tool without changing tool semantics

### Requirement: Deterministic Decision Priority
The final recommendation SHALL apply deterministic precedence in this exact order:
`escalate` > `deny` > `approve`.

#### Scenario: Escalate dominates mixed outcomes
- GIVEN one or more escalate-level signals and any number of deny/pass signals
- WHEN decision is resolved
- THEN final `decision` is `escalate`

#### Scenario: Deny dominates pass outcomes
- GIVEN no escalate-level signals and one or more deny-level signals
- WHEN decision is resolved
- THEN final `decision` is `deny`

#### Scenario: Approve requires all-clear results
- GIVEN no escalate-level and no deny-level signals
- WHEN decision is resolved
- THEN final `decision` is `approve`

### Requirement: Conflict Resolution for Multi-Check Findings
The agent SHALL normalize heterogeneous tool outputs into a common internal signal model
before final decision resolution.

#### Scenario: Policy escalate overrides budget deny
- GIVEN budget tool returns deny-level and policy tool returns escalate-level
- WHEN conflict is resolved
- THEN final `decision` is `escalate`

#### Scenario: Risk deny combines with other pass signals
- GIVEN risk tool returns deny-level and all other tools return pass-level
- WHEN conflict is resolved
- THEN final `decision` is `deny`

### Requirement: Tool Error Handling Without Recommendation Crash
The agent SHALL treat tool exceptions and structured tool error payloads as non-fatal to
recommendation generation.

#### Scenario: Tool exception is captured and recommendation still returned
- GIVEN a tool raises an exception during a recommendation run
- WHEN the agent handles the request
- THEN the overall flow does not crash
- AND a `ProcurementRecommendation` is still returned
- AND final `decision` is `escalate`

#### Scenario: Tool-reported error payload is treated as escalate
- GIVEN a tool returns a payload containing an `error` field
- WHEN signals are normalized
- THEN that tool contributes an escalate-equivalent failure signal
- AND the final rationale includes the tool failure summary

### Requirement: Failure Transparency in Rationale
The agent SHALL include decision-driving evidence and tool failure context in
`ProcurementRecommendation.rationale`.

#### Scenario: Rationale includes concrete check evidence
- GIVEN one or more tools produce policy IDs, budget details, or risk summaries
- WHEN rationale is generated
- THEN rationale references concrete findings that drove the decision

#### Scenario: Rationale includes failing tool context
- GIVEN a tool fails or reports `error`
- WHEN rationale is generated
- THEN rationale includes the failing tool identity and error summary
- AND rationale remains non-empty

### Requirement: System Prompt Constraints
The agent system prompt SHALL constrain model behavior to the procurement contract while
preserving deterministic code-side enforcement.

#### Scenario: Prompt enforces tool usage and output contract
- GIVEN the configured system prompt
- WHEN recommendation generation is attempted
- THEN prompt requires calling all four checks
- AND prompt requires decisions constrained to `approve | deny | escalate`
- AND prompt requires evidence-based, non-empty rationale

#### Scenario: Prompt does not supersede deterministic resolver
- GIVEN any model output tendency conflicting with priority policy
- WHEN final decision is computed
- THEN deterministic post-processing logic remains source of truth
- AND final decision follows `escalate > deny > approve`
