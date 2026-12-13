# Examples

`synthetic_factorial.csv` is a synthetic two-factor, three-level factorial. It is not a laboratory result.

Factors, in the units written in the file:

- Temperature, °C, levels 40, 50, 60
- Time, min, levels 10, 20, 30

The two responses were generated, then rounded to two decimal places, from

```
Yield    = 70 + 0.40 (T − 50) − 0.15 (t − 20) + 0.010 (T − 50)(t − 20)
Impurity =  2 + 0.02 (T − 50) + 0.05 (t − 20)
```

with T in °C and t in minutes. There is no added noise. The center point (50 °C, 20 min) is repeated three times so a pure-error estimate is possible.

To use it: start DoE Studio, create two numeric factors with those ranges, generate or paste a design with the same nine distinct conditions plus the repeated center, and import the response columns. The file is an illustration, not a stored `.doestudio` project.
