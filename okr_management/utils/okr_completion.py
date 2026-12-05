from __future__ import annotations

import frappe
from frappe.utils import flt

from okr_management.utils.okr_calculations import calculate_action_item_progress, calculate_metric_progress


def metric_with_current_value(metric, current_value):
	if isinstance(metric, dict):
		values = dict(metric)
	elif callable(getattr(metric, "as_dict", None)):
		values = metric.as_dict()
	else:
		values = dict(vars(metric))
	values["current_value"] = current_value
	return frappe._dict(values)


def metric_target_met(metric, current_value) -> bool:
	if current_value is None:
		return False
	current = flt(current_value)
	if metric.metric_type == "Boolean":
		return bool(current)
	if metric.metric_type == "Percentage":
		return current >= 100
	target = flt(metric.target_value)
	if metric.metric_direction == "Decrease":
		return current == target
	return current >= target


def is_action_complete(action, kr, current_value) -> bool:
	metric = action if action.metric_type and action.target_value is not None else kr
	measured = metric_with_current_value(metric, current_value)
	return (
		action.status not in {"Blocked", "At Risk"}
		and flt(calculate_action_item_progress(metric_with_current_value(action, current_value), kr)) >= 100
		and metric_target_met(measured, current_value)
	)


def is_key_result_complete(kr, actions, latest_values=None) -> bool:
	latest_values = latest_values or {}
	if kr.status in {"Blocked", "At Risk"} or (kr.action_item_count or 0) != len(actions):
		return False
	if actions:
		return flt(kr.target_progress) >= 100 and all(
			is_action_complete(action, kr, latest_values.get(action.name, action.current_value))
			for action in actions
		)
	return calculate_metric_progress(
		kr.baseline_value,
		kr.current_value,
		kr.target_value,
		kr.metric_direction or "Increase",
		kr.metric_type,
	) >= 100


def get_latest_submitted_checkin_values(action_names):
	if not action_names:
		return {}
	return {
		row.action_item: row.current_value
		for row in frappe.db.sql(
			"""
			select ci.action_item, ci.current_value
			from `tabOKR Check In` ci
			where ci.status = 'Submitted'
			  and ci.action_item in %(actions)s
			  and not exists (
				select 1
				from `tabOKR Check In` newer
				where newer.status = 'Submitted'
				  and newer.action_item = ci.action_item
				  and (
					newer.checkin_date > ci.checkin_date
					or (newer.checkin_date = ci.checkin_date and newer.creation > ci.creation)
				  )
			  )
			""",
			{"actions": tuple(action_names)},
			as_dict=True,
		)
	}


def verify_objective_completion(
	objectives,
	get_key_results,
	get_action_items,
	*,
	key_results=None,
	action_items=None,
	latest_values=None,
) -> None:
	candidates = [obj for obj in objectives if obj.status != "Draft" and flt(obj.progress) == 100]
	if not candidates:
		return
	if key_results is None:
		key_results = get_key_results([obj.name for obj in candidates], limit=0)
	else:
		candidate_names = {obj.name for obj in candidates}
		key_results = [kr for kr in key_results if kr.objective in candidate_names]
	kr_by_name = {kr.name: kr for kr in key_results}
	if action_items is None:
		actions = get_action_items(list(kr_by_name), limit=0)
	else:
		actions = [action for action in action_items if action.parent_key_result in kr_by_name]
	if latest_values is None:
		latest_values = get_latest_submitted_checkin_values([action.name for action in actions])
	actions_by_kr = {}
	for action in actions:
		actions_by_kr.setdefault(action.parent_key_result, []).append(action)
	incomplete = {
		kr.objective
		for kr in key_results
		if not is_key_result_complete(kr, actions_by_kr.get(kr.name, []), latest_values)
	}
	for obj in candidates:
		obj["completion_verified"] = bool(
			any(kr.objective == obj.name for kr in key_results)
			and obj.name not in incomplete
		)
