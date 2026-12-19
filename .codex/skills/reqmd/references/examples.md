# ReqMd Examples

Use these as compact before/after patterns.

## Add Software Requirement

User request: "Add a software requirement for brake lamp activation when the pedal is pressed."

Requirement document (`SwReq.md`):

````markdown
## [SW_BLC_PEDAL_ON](@) Brake pedal pressed handling

```yaml
Type: Functional
Status: Draft
```

- When [ignition_status](=) is on and [brake_pedal_status](=) is pressed, the software shall activate [brake_lamp_request](=).

## Notes

This GeneralSection is not indexed.
````

Identifier index:

```markdown
## [SW_BLC_PEDAL_ON](SwReq.md#sw_blc_pedal_on-brake-pedal-pressed-handling)

- [ignition_status](=#ignition_status)
- [brake_pedal_status](=#brake_pedal_status)
- [brake_lamp_request](=#brake_lamp_request)
```

Helper index:

```markdown
## ignition_status

- [SW_BLC_PEDAL_ON](@#sw_blc_pedal_on)

## brake_pedal_status

- [SW_BLC_PEDAL_ON](@#sw_blc_pedal_on)

## brake_lamp_request

- [SW_BLC_PEDAL_ON](@#sw_blc_pedal_on)
```

## Repair Missing Fragment

Before:

```markdown
- [SYS_BLC_PEDAL_ON](../sys/@)
- [observed_brake_lamp_request](../swqt/=)
```

After:

```markdown
- [SYS_BLC_PEDAL_ON](../sys/@#sys_blc_pedal_on)
- [observed_brake_lamp_request](../swqt/=#observed_brake_lamp_request)
```

## Ignore GeneralSection Helpers

Before:

````markdown
## [SW_BLC_PEDAL_ON](@) Brake pedal pressed handling

- When [brake_pedal_status](=) is pressed, the software shall set [brake_lamp_request](=) active.

## Notes

- [draft_signal_name](=) is only a note and is not indexed.
````

After:

```markdown
## brake_pedal_status

- [SW_BLC_PEDAL_ON](@#sw_blc_pedal_on)

## brake_lamp_request

- [SW_BLC_PEDAL_ON](@#sw_blc_pedal_on)

```

Do not create a `=.md` section for `draft_signal_name` unless it appears in a RequirementSection or the user explicitly promotes it to a requirement/design/test helper.

## Remove Index YAML

Before:

````markdown
## [SW_BLC_PEDAL_ON](SwReq.md#sw_blc_pedal_on-brake-pedal-pressed-handling)

```yaml
Status: Draft
```
````

After:

```markdown
## [SW_BLC_PEDAL_ON](SwReq.md#sw_blc_pedal_on-brake-pedal-pressed-handling)

```

## Scoped validation and impact

From the repository root, run these commands. The move is a preview.

```sh
python .codex/skills/reqmd/scripts/validate_reqmd.py reqmd/example --target sw
python .codex/skills/reqmd/scripts/analyze_impact.py reqmd/example 'sw/@#sw_blc_control'
python .codex/skills/reqmd/scripts/move_requirement.py reqmd/example 'sw/@#sw_blc_control' sw/control/Control.md
```

A confirmed connection in either direction establishes traceability. Review whether the connected item actually needs a change.
