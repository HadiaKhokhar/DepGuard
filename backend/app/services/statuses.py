"""The real scan stages. A scan only ever has one of these values."""
PENDING = "pending"
RETRIEVING = "retrieving_repository"
PARSING = "parsing_dependencies"
BUILDING_GRAPH = "building_graph"
CHECKING_VULNERABILITIES = "checking_vulnerabilities"
ANALYZING = "analyzing_supply_chain"
CALCULATING_RISK = "calculating_risk"
COMPLETED = "completed"
FAILED = "failed"

ACTIVE = (PENDING, RETRIEVING, PARSING, BUILDING_GRAPH,
          CHECKING_VULNERABILITIES, ANALYZING, CALCULATING_RISK)
