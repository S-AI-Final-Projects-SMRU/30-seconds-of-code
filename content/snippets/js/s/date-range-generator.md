---
title: Date range generator in JavaScript
shortTitle: Date range generator
language: javascript
tags: [date,function,generator]
cover: portal-timelapse
excerpt: Create a generator that generates all dates in a given range.
listed: true
dateModified: 2024-07-31
---

Generating a range of `Date` values is very common when working with any type of data that involves dates. Luckily, ES6 introduced **generators**, which can be used to create a generator function that yields all dates in a given range, allowing us to save memory and time.

> [!NOTE]
>
> If you're **not familiar with generator functions**, be sure to read the [range generator article](/js/s/range-generator) first.

As mentioned in [a previous post](/js/s/date-yesterday-today-tomorrow), we can manipulate `Date` objects using `Date.prototype.getDate()` and `Date.prototype.setDate()`. This allows us to easily **increment or decrement dates**.

Knowing that, we can construct a generator function that uses a `for` **loop** to iterate over the dates in the given range, incrementing by a specified step, allowing us to `yield` each date in the range.

```js
const dateRange = function* (start, end, step = 1) {
  for (
    let d = new Date(start);
    d < new Date(end);
    d.setDate(d.getDate() + step)
  )
    yield new Date(d);
};

[...dateRange('2021-06-01','2021-06-04')];
// [ 2021-06-01, 2021-06-02, 2021-06-03 ]
[...dateRange('2021-06-01','2021-06-01')];
// []
```

Because the loop condition is `d < new Date(end)`, `end` is exclusive, so passing equal `start` and `end` dates yields an empty sequence `[]`.

## Comparing with an eager array alternative

Instead of a generator, you can build and return the full array eagerly:

```js
const dateRangeArray = (start, end, step = 1) => {
  const dates = [];
  for (
    let d = new Date(start);
    d < new Date(end);
    d.setDate(d.getDate() + step)
  )
    dates.push(new Date(d));
  return dates;
};

dateRangeArray('2021-06-01', '2021-06-04');
// [ 2021-06-01, 2021-06-02, 2021-06-03 ]
dateRangeArray('2021-06-01', '2021-06-01');
// []
```

On `'2021-06-01'` to `'2021-06-04'`, both produce the same three `Date` objects. The difference is in intermediate representation and work: `dateRange` returns a lazy `Generator` that computes and yields one `Date` per `.next()` call, whereas `dateRangeArray` eagerly allocates an intermediate `dates` array and computes every `Date` up front even if the caller only reads the first item.
