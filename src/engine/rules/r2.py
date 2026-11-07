"""R2 consistency specification v1: stated persons must agree across the drawing. Deterministic."""
from src.engine.model import Evidence, Finding, Input
from src.extract.dana_accommodation import DanaAccommodation

RULE_ID, CLAUSE, RULE_SOURCE = 'R2', 'R2 consistency specification v1', 'R2-SPEC-v1'
RULE_EDITION = 'R2 consistency spec v1; SP suffix per BV NR467 Part A (July 2026) Ch 1 Sec 2 4.16.4'
APPLICABILITY = ('Internal consistency of information stated on the drawing; applies to any drawing that states '
                 'persons. Not a regulatory requirement: a FAIL means inconsistent stated information, '
                 'not a SOLAS or class violation.')
ASSUMPTIONS = (
    'SP suffix is the total number of persons aboard (BV NR467 Pt A, July 2026, Ch 1 Sec 2 4.16.4, as reported by the '
    'project owner); Dana V\'s assigned certificate and the governing edition are not verified.',
    'Each PERS. label is one cabin counted once; the forecastle sickbay carries no PERS. label and is not counted (owner visual review).',
)


def _input(name, value, ev, note=None):
    if value is None:
        return Input(name=name, value=None, unit='persons', status='MISSING')
    return Input(name=name, value=value, unit='persons', status='CONFIRMED', source=ev, note=note)


def evaluate(acc: DanaAccommodation) -> Finding:
    labels = acc.berth_labels
    singles = sum(1 for b in labels if b.capacity == 1)
    doubles = sum(1 for b in labels if b.capacity == 2)
    title, sp = acc.title_block_persons, acc.sp_persons
    inputs = (
        _input('drawn_berths', acc.drawn_berths if labels else None, labels[0].evidence if labels else None,
               f'{singles} single + {doubles} double PERS. labels ({len(labels)} labels)'),
        _input('title_block_persons', title.value if title else None, title.evidence if title else None),
        _input('sp_suffix', sp.value if sp else None, sp.evidence if sp else None),
        _input('breakdown_total', acc.breakdown_total if acc.cabin_breakdown else None,
               acc.cabin_breakdown[0].evidence if acc.cabin_breakdown else None,
               '; '.join(f'{g.deck.lower()} {g.count} {g.kind}' for g in acc.cabin_breakdown) or None),
    )
    evidence: list[Evidence] = [b.evidence for b in labels]
    evidence += [f.evidence for f in (title, sp) if f] + [g.evidence for g in acc.cabin_breakdown]
    if not evidence:
        raise ValueError('No accommodation evidence was extracted')
    common = dict(rule_id=RULE_ID, clause=CLAUSE, rule_edition=RULE_EDITION, rule_source=RULE_SOURCE,
                  source_grade='primary', unit='persons', inputs=inputs, evidence=tuple(evidence),
                  drawing_location=title.evidence if title else evidence[0],
                  confidence=min(e.confidence for e in evidence), applicability_reason=APPLICABILITY,
                  assumptions=ASSUMPTIONS, limit='drawn berths = title-block persons = SP suffix = cabin breakdown total')
    missing = tuple(i.name for i in inputs if i.status == 'MISSING')
    if missing:
        return Finding(**common, verdict='NOT_EVALUABLE', missing_inputs=missing,
                       arithmetic='Not evaluated, missing: ' + ', '.join(missing))
    values = {i.name: int(i.value) for i in inputs}
    spread = max(values.values()) - min(values.values())
    verdict = 'PASS' if spread == 0 else 'FAIL'
    steps = (f'drawn berths: {singles} * 1 + {doubles} * 2 = {values["drawn_berths"]}',
             f'title block: {values["title_block_persons"]}',
             f'class notation SP: {values["sp_suffix"]}',
             'cabin breakdown: ' + ' + '.join(f'{g.count} * {2 if g.kind == "double" else 1}' for g in acc.cabin_breakdown)
             + f' = {values["breakdown_total"]}',
             f'largest difference between sources: {spread}')
    return Finding(**common, verdict=verdict, measured_value=float(values['drawn_berths']), margin=float(-spread),
                   arithmetic='; '.join(steps), arithmetic_steps=steps,
                   warnings=() if verdict == 'PASS' else (
                       'Inconsistent stated information: ' + ', '.join(f'{k}={v}' for k, v in values.items()),))
