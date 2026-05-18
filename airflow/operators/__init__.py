from .print_operator import org_print_operator
from .service_operators import org_service_restart_operator, org_service_status_operator
from .disk_cleanup_operator import org_disk_cleanup_operator
from .db_query_operator import org_db_query_operator
from .http_health_check_operator import org_http_health_check_operator
from .log_rotate_operator import org_log_rotate_operator
from .process_kill_operator import org_process_kill_operator

# Canonical registry — key must match the operator_name stored in operator_registry table
OPERATOR_REGISTRY = {
    "OrgPrintOperator":          org_print_operator,
    "OrgServiceRestartOperator": org_service_restart_operator,
    "OrgServiceStatusOperator":  org_service_status_operator,
    "OrgDiskCleanupOperator":    org_disk_cleanup_operator,
    "OrgDbQueryOperator":        org_db_query_operator,
    "OrgHttpHealthCheckOperator":org_http_health_check_operator,
    "OrgLogRotateOperator":      org_log_rotate_operator,
    "OrgProcessKillOperator":    org_process_kill_operator,
}
