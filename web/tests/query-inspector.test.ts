import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { trace, focusLine, nextMismatch } from '../public/sql-check/model.js'

const report = JSON.parse(
  readFileSync(new URL('../public/payment-sql.json', import.meta.url), 'utf8'),
)

test('every payment inspector trace agrees with the independent DuckDB fixture in exact cents', () => {
  let trials = 0
  for (const fixture of report.cases) {
    for (const query of report.queries) {
      const result = fixture.results[query.id]
      const { payments, added } = trace(fixture, query.id)
      assert.equal(payments.length, fixture.payments.length)
      if (result.actual === null) {
        assert.deepEqual(added, [])
        assert.equal(query.id, 'Q1')
        assert.equal(fixture.id, 'empty')
      } else {
        const total = added.reduce(
          (acc: bigint, amount: string) => acc + BigInt(amount.replace('.', '')),
          0n,
        )
        assert.equal(total, BigInt(result.actual.replace('.', '')))
      }
      trials++
    }
  }
  assert.equal(trials, 24)
})

test('the selected line explains the operator that matters to the current case', () => {
  for (const fixture of report.cases) {
    const operators =
      fixture.id === 'empty'
        ? ['SUM(', 'SUM(', 'SUM(', 'SUM(']
        : ['JOIN items', 'DISTINCT', 'EXISTS', 'GROUP BY']
    for (const [i, query] of report.queries.entries()) {
      const row = focusLine(fixture, query)
      assert.ok(query.sql.split('\n')[row - 1].includes(operators[i]))
    }
  }
})

test('next mismatch visits each failing case once per cycle and stops on passing queries', () => {
  for (const query of report.queries) {
    let current = report.cases[0]
    const first = nextMismatch(report.cases, current, query.id)
    const expected = query.total - query.passed
    if (!expected) {
      assert.equal(first, null)
      continue
    }
    const seen = new Set()
    for (let i = 0; i < expected; i++) {
      current = nextMismatch(report.cases, current, query.id)
      assert.equal(current.results[query.id].passed, false)
      seen.add(current.id)
    }
    assert.equal(seen.size, expected)
    assert.equal(nextMismatch(report.cases, current, query.id), first)
  }
})
