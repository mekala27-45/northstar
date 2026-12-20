// Pure views over the evaluator's fixed queries and canonical decimal strings.
export function trace(fixture, query) {
  const payments = []
  const added = []
  for (const [order, value] of fixture.payments) {
    const delivered = fixture.orders.some(([id, status]) => id === order && status === 'delivered')
    const n = fixture.items.filter(([id]) => id === order).length
    let count = 0
    if (delivered && n) {
      if (query === 'Q1') count = n
      else if (query === 'Q2') count = added.includes(value) ? 0 : 1
      else count = 1
    }
    for (let i = 0; i < count; i++) added.push(value)
    const reason = !delivered ? 'Excluded' : !n ? 'No item' : !count ? 'Same value' : count + '×'
    payments.push([order, value, reason])
  }
  return { payments, added }
}
export function explain(fixture, query) {
  if (fixture.id === 'empty')
    return query === 'Q1'
      ? 'SUM returns NULL with no rows. There is no numeric difference to calculate.'
      : 'COALESCE converts the empty sum to the required zero.'
  if (query === 'Q1' && fixture.id === 'fanout')
    return 'Both items on order 101 match the same 60.00 payment. The join counts it twice. Order 103 contributes another 50.00.'
  if (query === 'Q1' && fixture.id === 'split')
    return 'Each item matches both installments. Two payments become four rows.'
  if (query === 'Q1')
    return 'The join happens to work here because each eligible order has just one item.'
  if (query === 'Q2')
    return fixture.results.Q2.passed
      ? 'DISTINCT keeps one copy of each amount. It works here because eligible payments have different values.'
      : 'DISTINCT discards a legitimate second payment because its amount matches the first.'
  if (query === 'Q3')
    return 'EXISTS checks whether the order has an item. Each eligible payment contributes once.'
  return 'Grouping the items produces one key per order. Each eligible payment matches exactly one key.'
}

// Keep the selected SQL verbatim. Return a 1-based location in the recorded text.
export function focusLine(fixture, query) {
  const token =
    fixture.id === 'empty'
      ? 'SUM('
      : { Q1: 'JOIN items', Q2: 'DISTINCT', Q3: 'EXISTS', Q4: 'GROUP BY' }[query.id]
  const lines = query.sql.split('\n')
  return lines.findIndex((line) => line.includes(token)) + 1
}

export function nextMismatch(cases, fixture, queryId) {
  const index = cases.indexOf(fixture)
  for (let i = 1; i <= cases.length; i++) {
    const candidate = cases[(index + i) % cases.length]
    if (!candidate.results[queryId].passed) return candidate
  }
  return null
}
