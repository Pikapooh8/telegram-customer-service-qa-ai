"""Fail-closed authorization for the server integration API."""
import os,hmac
def parse_ids(value):
    return {int(x.strip()) for x in value.split(",") if x.strip()}
def valid_key(presented,configured):
    return bool(configured and len(configured)>=32 and presented and hmac.compare_digest(presented.encode(),configured.encode()))
def visible_groups(enabled,allowed,scope):
    return sorted(set(enabled)&set(allowed)&set(scope))
