import { strict as assert } from 'node:assert';
import { test } from 'node:test';

export function add(a: number, b: number): number {
  return a + b;
}

test('adding two numbers', () => {
  assert.equal(add(1, 2), 3);
});
