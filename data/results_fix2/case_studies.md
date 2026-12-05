# Qualitative Case Studies

## AST-Only Wins (`ast_valid and not raw_valid`)

### Lang-10 (`CASE_FD437D91`)

**Pre-Fix Enclosing Method (`escapeRegex`, lines 303-343; inlined in both conditions: True):**
```java
 303 |     private static StringBuilder escapeRegex(StringBuilder regex, String value, boolean unquote) {
 304 |         boolean wasWhite= false;
 305 |         for(int i= 0; i<value.length(); ++i) {
 306 |             char c= value.charAt(i);
 307 |             if(Character.isWhitespace(c)) {
 308 |                 if(!wasWhite) {
 309 |                     wasWhite= true;
 310 |                     regex.append("\\s*+");
 311 |                 }
 312 |                 continue;
 313 |             }
 314 |             wasWhite= false;
 315 |             switch(c) {
 316 |             case '\'':
 317 |                 if(unquote) {
 318 |                     if(++i==value.length()) {
 319 |                         return regex;
 320 |                     }
 321 |                     c= value.charAt(i);
 322 |                 }
 323 |                 break;
 324 |             case '?':
 325 |             case '[':
 326 |             case ']':
 327 |             case '(':
 328 |             case ')':
 329 |             case '{':
 330 |             case '}':
 331 |             case '\\':
 332 |             case '|':
 333 |             case '*':
 334 |             case '+':
 335 |             case '^':
 336 |             case '$':
 337 |             case '.':
 338 |                 regex.append('\\');
 339 |             }
 340 |             regex.append(c);
 341 |         }
 342 |         return regex;
 343 |     }
```

**Raw Git Diff:**
```diff
diff --git aa/src/main/java/org/apache/commons/lang3/time/FastDateParser.java bb/src/main/java/org/apache/commons/lang3/time/FastDateParser.java
index a01159b..8df302f 100644
--- aa/src/main/java/org/apache/commons/lang3/time/FastDateParser.java
+++ bb/src/main/java/org/apache/commons/lang3/time/FastDateParser.java
@@ -301,17 +301,8 @@ public class FastDateParser implements DateParser, Serializable {
      * @return The <code>StringBuilder</code>
      */
     private static StringBuilder escapeRegex(StringBuilder regex, String value, boolean unquote) {
-        boolean wasWhite= false;
         for(int i= 0; i<value.length(); ++i) {
             char c= value.charAt(i);
-            if(Character.isWhitespace(c)) {
-                if(!wasWhite) {
-                    wasWhite= true;
-                    regex.append("\\s*+");
-                }
-                continue;
-            }
-            wasWhite= false;
             switch(c) {
             case '\'':
                 if(unquote) {
```

**Normalized GumTree Edit Script:**
```text
File: src/main/java/org/apache/commons/lang3/time/FastDateParser.java
Enclosing Method: escapeRegex
AST Edit Operations (3):
  1. DELETE VariableDeclarationStatement :: `boolean wasWhite= false;` [pre-fix line 304]
  2. DELETE IfStatement :: `if(Character.isWhitespace(c)) { if(!wasWhite) { wasWhite= true; regex.append("\\s*+"); } continue; }` [pre-fix lines 307-313]
  3. DELETE ExpressionStatement :: `wasWhite= false;` [pre-fix line 314]
```

#### Control (`raw_diff`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** `src/main/java/org/apache/commons/lang3/time/FastDateParser.java`
- **Harness Oracle Outcome:** `FAIL_FAIL` (harness_prefix_failure_type=`sut_runtime_exception`, details=`java.text.ParseException: Unparseable date: "202401" does not match (\p{IsNd}++) (\p{IsNd}++)`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.time;

import org.junit.Test;

import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

import static org.junit.Assert.*;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() throws Exception {
        // Pattern contains a literal space between year and month.
        // Pre-fix escapeRegex turns whitespace into "\\s*+", allowing the parser to accept
        // inputs with *no* space. Post-fix should require the literal space.
        FastDateParser parser = new FastDateParser("yyyy MM", TimeZone.getTimeZone("UTC"), Locale.US);

        // Missing the required space between year and month.
        Date parsed = parser.parse("202401");

        // Correct behavior: should not parse because the pattern requires a space.
        assertNull("Parser should reject input that omits literal whitespace from the pattern", parsed);
    }
}
```

#### Treatment (`ast_edit`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** `src/main/java/org/apache/commons/lang3/time/FastDateParser.java`
- **Harness Oracle Outcome:** `VALID_ASSERTION` (harness_prefix_failure_type=`assertion_failure`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.time;

import org.junit.Test;

import java.text.ParsePosition;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

import static org.junit.Assert.*;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // Pattern contains a literal space between two quoted literals.
        // Correct behavior: the parser should require an actual space in the input.
        // Buggy behavior (pre-fix): whitespace in literals is converted to \\s*+ and becomes optional.
        FastDateParser parser = new FastDateParser("'A' 'B'", TimeZone.getTimeZone("UTC"), Locale.US);

        // Input without the space should NOT parse.
        ParsePosition pos = new ParsePosition(0);
        Date parsed = parser.parse("AB", pos);

        assertNull("Whitespace inside quoted literals must be treated as a literal space, not as optional whitespace", parsed);
        assertEquals("On failure, ParsePosition index should remain at start", 0, pos.getIndex());
    }
}
```

### Math-19 (`CASE_31E10723`)

**Pre-Fix Enclosing Method (`checkParameters`, lines 504-561; inlined in both conditions: True):**
```java
 504 |     private void checkParameters() {
 505 |         final double[] init = getStartPoint();
 506 |         final double[] lB = getLowerBound();
 507 |         final double[] uB = getUpperBound();
 508 | 
 509 |         // Checks whether there is at least one finite bound value.
 510 |         boolean hasFiniteBounds = false;
 511 |         for (int i = 0; i < lB.length; i++) {
 512 |             if (!Double.isInfinite(lB[i]) ||
 513 |                 !Double.isInfinite(uB[i])) {
 514 |                 hasFiniteBounds = true;
 515 |                 break;
 516 |             }
 517 |         }
 518 |         // Checks whether there is at least one infinite bound value.
 519 |         boolean hasInfiniteBounds = false;
 520 |         if (hasFiniteBounds) {
 521 |             for (int i = 0; i < lB.length; i++) {
 522 |                 if (Double.isInfinite(lB[i]) ||
 523 |                     Double.isInfinite(uB[i])) {
 524 |                     hasInfiniteBounds = true;
 525 |                     break;
 526 |                 }
 527 |             }
 528 | 
 529 |             if (hasInfiniteBounds) {
 530 |                 // If there is at least one finite bound, none can be infinite,
 531 |                 // because mixed cases are not supported by the current code.
 532 |                 throw new MathUnsupportedOperationException();
 533 |             } else {
 534 |                 // Convert API to internal handling of boundaries.
 535 |                 boundaries = new double[2][];
 536 |                 boundaries[0] = lB;
 537 |                 boundaries[1] = uB;
 538 | 
 539 |                 // Abort early if the normalization will overflow (cf. "encode" method).
 540 |             }
 541 |         } else {
 542 |             // Convert API to internal handling of boundaries.
 543 |             boundaries = null;
 544 |         }
 545 | 
 546 |         if (inputSigma != null) {
 547 |             if (inputSigma.length != init.length) {
 548 |                 throw new DimensionMismatchException(inputSigma.length, init.length);
 549 |             }
 550 |             for (int i = 0; i < init.length; i++) {
 551 |                 if (inputSigma[i] < 0) {
 552 |                     throw new NotPositiveException(inputSigma[i]);
 553 |                 }
 554 |                 if (boundaries != null) {
 555 |                     if (inputSigma[i] > boundaries[1][i] - boundaries[0][i]) {
 556 |                         throw new OutOfRangeException(inputSigma[i], 0, boundaries[1][i] - boundaries[0][i]);
 557 |                     }
 558 |                 }
 559 |             }
 560 |         }
 561 |     }
```

**Raw Git Diff:**
```diff
diff --git aa/src/main/java/org/apache/commons/math3/optimization/direct/CMAESOptimizer.java bb/src/main/java/org/apache/commons/math3/optimization/direct/CMAESOptimizer.java
index 51d1c64..f6a4f28 100644
--- aa/src/main/java/org/apache/commons/math3/optimization/direct/CMAESOptimizer.java
+++ bb/src/main/java/org/apache/commons/math3/optimization/direct/CMAESOptimizer.java
@@ -537,6 +537,19 @@ public class CMAESOptimizer
                 boundaries[1] = uB;
 
                 // Abort early if the normalization will overflow (cf. "encode" method).
+                for (int i = 0; i < lB.length; i++) {
+                    if (Double.isInfinite(boundaries[1][i] - boundaries[0][i])) {
+                        final double max = Double.MAX_VALUE + boundaries[0][i];
+                        final NumberIsTooLargeException e
+                            = new NumberIsTooLargeException(boundaries[1][i],
+                                                            max,
+                                                            true);
+                        e.getContext().addMessage(LocalizedFormats.OVERFLOW);
+                        e.getContext().addMessage(LocalizedFormats.INDEX, i);
+
+                        throw e;
+                    }
+                }
             }
         } else {
             // Convert API to internal handling of boundaries.
```

**Normalized GumTree Edit Script:**
```text
File: src/main/java/org/apache/commons/math3/optimization/direct/CMAESOptimizer.java
Enclosing Method: checkParameters
AST Edit Operations (1):
  1. INSERT ForStatement into Block :: `for (int i = 0; i < lB.length; i++) { if (Double.isInfinite(boundaries[1][i] - boundaries[0][i])) { final double max = Double.MAX_VALUE + boundaries[0][i]; f...` [pre-fix: inserted before line 540]
```

#### Control (`raw_diff`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** `src/main/java/org/apache/commons/math3/optimization/direct/CMAESOptimizer.java`
- **Harness Oracle Outcome:** `FAIL_FAIL` (harness_prefix_failure_type=`sut_runtime_exception`, details=`org.apache.commons.math3.exception.NumberIsTooSmallException: 0 is smaller than the minimum (179,769,313,486,231,570,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000,000)`)
- **Final Candidate Test:**
```java
package org.apache.commons.math3.optimization.direct;

import org.apache.commons.math3.analysis.MultivariateFunction;
import org.apache.commons.math3.exception.NumberIsTooLargeException;
import org.apache.commons.math3.optimization.GoalType;
import org.apache.commons.math3.optimization.PointValuePair;
import org.junit.Test;

import static org.junit.Assert.*;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // Create bounds whose difference overflows to +Infinity.
        // This should be detected early in checkParameters() and reported as NumberIsTooLargeException.
        final double[] start = new double[] { 0.0 };
        final double[] lower = new double[] { Double.MAX_VALUE };
        final double[] upper = new double[] { Double.MAX_VALUE + Double.MAX_VALUE }; // -> +Infinity

        CMAESOptimizer opt = new CMAESOptimizer(2);
        MultivariateFunction f = new MultivariateFunction() {
            @Override
            public double value(double[] point) {
                return point[0] * point[0];
            }
        };

        try {
            opt.optimize(10, f, GoalType.MINIMIZE, start, lower, upper);
            fail("Expected NumberIsTooLargeException due to overflow in (upper-lower) range.");
        } catch (NumberIsTooLargeException ex) {
            // Post-fix behavior: overflow is detected and reported with this exception type.
            assertTrue("Exception should indicate that the upper bound is too large",
                       ex.getMessage() != null && ex.getMessage().length() > 0);
        }
    }
}
```

#### Treatment (`ast_edit`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** `src/main/java/org/apache/commons/math3/optimization/direct/CMAESOptimizer.java`
- **Harness Oracle Outcome:** `VALID_ASSERTION` (harness_prefix_failure_type=`assertion_failure`)
- **Final Candidate Test:**
```java
package org.apache.commons.math3.optimization.direct;

import org.apache.commons.math3.analysis.MultivariateFunction;
import org.apache.commons.math3.exception.NumberIsTooLargeException;
import org.apache.commons.math3.optimization.GoalType;
import org.apache.commons.math3.optimization.PointValuePair;
import org.junit.Test;

import static org.junit.Assert.*;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // Bounds chosen so that (upper - lower) overflows to +Infinity.
        // This should be detected early by checkParameters() and reported as NumberIsTooLargeException.
        final double[] start = new double[] { 0.0 };
        final double[] lower = new double[] { -Double.MAX_VALUE };
        final double[] upper = new double[] { Double.MAX_VALUE };

        CMAESOptimizer opt = new CMAESOptimizer(4);
        MultivariateFunction f = new MultivariateFunction() {
            @Override
            public double value(double[] point) {
                return point[0] * point[0];
            }
        };

        try {
            // Any maxEval is fine: the bug happens before evaluations, in parameter checking.
            opt.optimize(10, f, GoalType.MINIMIZE, start, lower, upper);
            fail("Expected NumberIsTooLargeException due to overflow in (upper-lower) normalization range");
        } catch (NumberIsTooLargeException ex) {
            // Expected after fix.
            assertTrue(ex.getMessage() != null && ex.getMessage().length() > 0);
        }
    }
}
```

## Raw-Only Wins (`raw_valid and not ast_valid`)

### Lang-21 (`CASE_1B29BE3D`)

**Pre-Fix Enclosing Method (`isSameLocalTime`, lines 258-270; inlined in both conditions: True):**
```java
 258 |     public static boolean isSameLocalTime(Calendar cal1, Calendar cal2) {
 259 |         if (cal1 == null || cal2 == null) {
 260 |             throw new IllegalArgumentException("The date must not be null");
 261 |         }
 262 |         return (cal1.get(Calendar.MILLISECOND) == cal2.get(Calendar.MILLISECOND) &&
 263 |                 cal1.get(Calendar.SECOND) == cal2.get(Calendar.SECOND) &&
 264 |                 cal1.get(Calendar.MINUTE) == cal2.get(Calendar.MINUTE) &&
 265 |                 cal1.get(Calendar.HOUR) == cal2.get(Calendar.HOUR) &&
 266 |                 cal1.get(Calendar.DAY_OF_YEAR) == cal2.get(Calendar.DAY_OF_YEAR) &&
 267 |                 cal1.get(Calendar.YEAR) == cal2.get(Calendar.YEAR) &&
 268 |                 cal1.get(Calendar.ERA) == cal2.get(Calendar.ERA) &&
 269 |                 cal1.getClass() == cal2.getClass());
 270 |     }
```

**Raw Git Diff:**
```diff
diff --git aa/src/main/java/org/apache/commons/lang3/time/DateUtils.java bb/src/main/java/org/apache/commons/lang3/time/DateUtils.java
index 9a24c00..52a4436 100644
--- aa/src/main/java/org/apache/commons/lang3/time/DateUtils.java
+++ bb/src/main/java/org/apache/commons/lang3/time/DateUtils.java
@@ -262,7 +262,7 @@ public class DateUtils {
         return (cal1.get(Calendar.MILLISECOND) == cal2.get(Calendar.MILLISECOND) &&
                 cal1.get(Calendar.SECOND) == cal2.get(Calendar.SECOND) &&
                 cal1.get(Calendar.MINUTE) == cal2.get(Calendar.MINUTE) &&
-                cal1.get(Calendar.HOUR) == cal2.get(Calendar.HOUR) &&
+                cal1.get(Calendar.HOUR_OF_DAY) == cal2.get(Calendar.HOUR_OF_DAY) &&
                 cal1.get(Calendar.DAY_OF_YEAR) == cal2.get(Calendar.DAY_OF_YEAR) &&
                 cal1.get(Calendar.YEAR) == cal2.get(Calendar.YEAR) &&
                 cal1.get(Calendar.ERA) == cal2.get(Calendar.ERA) &&
```

**Normalized GumTree Edit Script:**
```text
File: src/main/java/org/apache/commons/lang3/time/DateUtils.java
Enclosing Method: isSameLocalTime
AST Edit Operations (2):
  1. UPDATE QualifiedName: `Calendar.HOUR` -> `Calendar.HOUR_OF_DAY` [pre-fix line 265]
  2. UPDATE QualifiedName: `Calendar.HOUR` -> `Calendar.HOUR_OF_DAY` [pre-fix line 265]
```

#### Control (`raw_diff`)
- **Retries (`run_test` attempts):** 2
- **`get_context` files requested:** None
- **Harness Oracle Outcome:** `VALID_ASSERTION` (harness_prefix_failure_type=`assertion_failure`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.time;

import org.junit.Test;

import java.util.Calendar;
import java.util.GregorianCalendar;
import java.util.TimeZone;

import static org.junit.Assert.*;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        TimeZone tz = TimeZone.getTimeZone("UTC");

        Calendar cal1 = new GregorianCalendar(tz);
        cal1.clear();
        cal1.set(2020, Calendar.JANUARY, 1, 1, 15, 30);
        cal1.set(Calendar.MILLISECOND, 123);

        Calendar cal2 = new GregorianCalendar(tz);
        cal2.clear();
        cal2.set(2020, Calendar.JANUARY, 1, 13, 15, 30);
        cal2.set(Calendar.MILLISECOND, 123);

        // Sanity: they differ by 12 hours.
        assertTrue(cal1.getTimeInMillis() != cal2.getTimeInMillis());

        // Correct behavior: different hour-of-day means not the same local time.
        assertFalse("Calendars with different HOUR_OF_DAY (1 vs 13) must not be considered same local time",
                DateUtils.isSameLocalTime(cal1, cal2));
    }
}
```

#### Treatment (`ast_edit`)
- **Retries (`run_test` attempts):** 3
- **`get_context` files requested:** None
- **Harness Oracle Outcome:** `FAIL_FAIL` (harness_prefix_failure_type=`assertion_failure`, details=`junit.framework.AssertionFailedError: Sanity: HOUR fields should differ`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.time;

import org.junit.Test;
import static org.junit.Assert.*;

import java.util.Calendar;
import java.util.GregorianCalendar;
import java.util.TimeZone;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        TimeZone tz = TimeZone.getTimeZone("UTC");

        Calendar cal1 = new GregorianCalendar(tz);
        cal1.clear();
        cal1.set(2020, Calendar.JANUARY, 1, 13, 0, 0);
        cal1.set(Calendar.MILLISECOND, 0);

        Calendar cal2 = new GregorianCalendar(tz);
        cal2.clear();
        cal2.set(2020, Calendar.JANUARY, 1, 13, 0, 0);
        cal2.set(Calendar.MILLISECOND, 0);

        // Force an inconsistent 12-hour field while keeping the 24-hour field the same.
        cal2.set(Calendar.HOUR, 13);

        assertEquals(13, cal1.get(Calendar.HOUR_OF_DAY));
        assertEquals(13, cal2.get(Calendar.HOUR_OF_DAY));
        assertTrue("Sanity: HOUR fields should differ", cal1.get(Calendar.HOUR) != cal2.get(Calendar.HOUR));

        // Correct behavior (post-fix): true because HOUR_OF_DAY and other fields match.
        assertTrue(DateUtils.isSameLocalTime(cal1, cal2));
    }
}
```

### Lang-22 (`CASE_3BED5016`)

**Pre-Fix Enclosing Method (`greatestCommonDivisor`, lines 581-624; inlined in both conditions: True):**
```java
 581 |     private static int greatestCommonDivisor(int u, int v) {
 582 |         // From Commons Math:
 583 |         //if either operand is abs 1, return 1:
 584 |         if (Math.abs(u) <= 1 || Math.abs(v) <= 1) {
 585 |             return 1;
 586 |         }
 587 |         // keep u and v negative, as negative integers range down to
 588 |         // -2^31, while positive numbers can only be as large as 2^31-1
 589 |         // (i.e. we can't necessarily negate a negative number without
 590 |         // overflow)
 591 |         if (u>0) { u=-u; } // make u negative
 592 |         if (v>0) { v=-v; } // make v negative
 593 |         // B1. [Find power of 2]
 594 |         int k=0;
 595 |         while ((u&1)==0 && (v&1)==0 && k<31) { // while u and v are both even...
 596 |             u/=2; v/=2; k++; // cast out twos.
 597 |         }
 598 |         if (k==31) {
 599 |             throw new ArithmeticException("overflow: gcd is 2^31");
 600 |         }
 601 |         // B2. Initialize: u and v have been divided by 2^k and at least
 602 |         //     one is odd.
 603 |         int t = ((u&1)==1) ? v : -(u/2)/*B3*/;
 604 |         // t negative: u was odd, v may be even (t replaces v)
 605 |         // t positive: u was even, v is odd (t replaces u)
 606 |         do {
 607 |             /* assert u<0 && v<0; */
 608 |             // B4/B3: cast out twos from t.
 609 |             while ((t&1)==0) { // while t is even..
 610 |                 t/=2; // cast out twos
 611 |             }
 612 |             // B5 [reset max(u,v)]
 613 |             if (t>0) {
 614 |                 u = -t;
 615 |             } else {
 616 |                 v = t;
 617 |             }
 618 |             // B6/B3. at this point both u and v should be odd.
 619 |             t = (v - u)/2;
 620 |             // |u| larger: t positive (replace u)
 621 |             // |v| larger: t negative (replace v)
 622 |         } while (t!=0);
 623 |         return -u*(1<<k); // gcd is u*2^k
 624 |     }
```

**Raw Git Diff:**
```diff
diff --git aa/src/main/java/org/apache/commons/lang3/math/Fraction.java bb/src/main/java/org/apache/commons/lang3/math/Fraction.java
index b36a156..bf15a49 100644
--- aa/src/main/java/org/apache/commons/lang3/math/Fraction.java
+++ bb/src/main/java/org/apache/commons/lang3/math/Fraction.java
@@ -580,8 +580,14 @@ public final class Fraction extends Number implements Comparable<Fraction> {
      */
     private static int greatestCommonDivisor(int u, int v) {
         // From Commons Math:
+        if ((u == 0) || (v == 0)) {
+            if ((u == Integer.MIN_VALUE) || (v == Integer.MIN_VALUE)) {
+                throw new ArithmeticException("overflow: gcd is 2^31");
+            }
+            return Math.abs(u) + Math.abs(v);
+        }
         //if either operand is abs 1, return 1:
-        if (Math.abs(u) <= 1 || Math.abs(v) <= 1) {
+        if (Math.abs(u) == 1 || Math.abs(v) == 1) {
             return 1;
         }
         // keep u and v negative, as negative integers range down to
```

**Normalized GumTree Edit Script:**
```text
File: src/main/java/org/apache/commons/lang3/math/Fraction.java
Enclosing Method: greatestCommonDivisor
AST Edit Operations (3):
  1. INSERT IfStatement into Block :: `if ((u == 0) || (v == 0)) { if ((u == Integer.MIN_VALUE) || (v == Integer.MIN_VALUE)) { throw new ArithmeticException("overflow: gcd is 2^31"); } return Math...` [pre-fix: inserted before line 583]
  2. UPDATE INFIX_EXPRESSION_OPERATOR: `<=` -> `==` [pre-fix line 584]
  3. UPDATE INFIX_EXPRESSION_OPERATOR: `<=` -> `==` [pre-fix line 584]
```

#### Control (`raw_diff`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** `src/main/java/org/apache/commons/lang3/math/Fraction.java`
- **Harness Oracle Outcome:** `VALID_ASSERTION` (harness_prefix_failure_type=`assertion_failure`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.math;

import org.junit.Test;
import static org.junit.Assert.*;

import java.lang.reflect.Method;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() throws Exception {
        // greatestCommonDivisor is private; invoke via reflection.
        Method m = Fraction.class.getDeclaredMethod("greatestCommonDivisor", int.class, int.class);
        m.setAccessible(true);

        // Correct behavior: gcd(0, 2) == 2 (and gcd(0, -2) == 2).
        // Pre-fix buggy behavior returns 1 due to Math.abs(u) <= 1 shortcut.
        assertEquals(2, ((Integer) m.invoke(null, 0, 2)).intValue());
        assertEquals(2, ((Integer) m.invoke(null, 0, -2)).intValue());
    }
}
```

#### Treatment (`ast_edit`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** `src/main/java/org/apache/commons/lang3/math/Fraction.java`
- **Harness Oracle Outcome:** `FAIL_FAIL` (harness_prefix_failure_type=`assertion_failure`, details=`junit.framework.AssertionFailedError: expected:<0/[1]> but was:<0/[2]>`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.math;

import org.junit.Test;
import static org.junit.Assert.*;

/**
 * Bug reproducer for Fraction.greatestCommonDivisor handling of zero inputs.
 */
public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // Creating a fraction with numerator 0 should be allowed and should reduce to 0/1.
        // Internally this requires gcd(0, denominator) to return |denominator|.
        Fraction f = Fraction.getFraction(0, 2);
        assertEquals("0/1", f.toString());
        assertEquals(0, f.getNumerator());
        assertEquals(1, f.getDenominator());
    }
}
```

## Shared Failures (`not ast_valid and not raw_valid`)

### Lang-1 (`CASE_AD630962`)

**Pre-Fix Enclosing Method (`createNumber`, lines 450-614; inlined in both conditions: True):**
```java
 450 |     public static Number createNumber(final String str) throws NumberFormatException {
 451 |         if (str == null) {
 452 |             return null;
 453 |         }
 454 |         if (StringUtils.isBlank(str)) {
 455 |             throw new NumberFormatException("A blank string is not a valid number");
 456 |         }
 457 |         // Need to deal with all possible hex prefixes here
 458 |         final String[] hex_prefixes = {"0x", "0X", "-0x", "-0X", "#", "-#"};
 459 |         int pfxLen = 0;
 460 |         for(final String pfx : hex_prefixes) {
 461 |             if (str.startsWith(pfx)) {
 462 |                 pfxLen += pfx.length();
 463 |                 break;
 464 |             }
 465 |         }
 466 |         if (pfxLen > 0) { // we have a hex number
 467 |             final int hexDigits = str.length() - pfxLen;
 468 |             if (hexDigits > 16) { // too many for Long
 469 |                 return createBigInteger(str);
 470 |             }
 471 |             if (hexDigits > 8) { // too many for an int
 472 |                 return createLong(str);
 473 |             }
 474 |             return createInteger(str);
 475 |         }
 476 |         final char lastChar = str.charAt(str.length() - 1);
 477 |         String mant;
 478 |         String dec;
 479 |         String exp;
 480 |         final int decPos = str.indexOf('.');
 481 |         final int expPos = str.indexOf('e') + str.indexOf('E') + 1; // assumes both not present
 482 |         // if both e and E are present, this is caught by the checks on expPos (which prevent IOOBE)
 483 |         // and the parsing which will detect if e or E appear in a number due to using the wrong offset
 484 | 
 485 |         int numDecimals = 0; // Check required precision (LANG-693)
 486 |         if (decPos > -1) { // there is a decimal point
 487 | 
 488 |             if (expPos > -1) { // there is an exponent
 489 |                 if (expPos < decPos || expPos > str.length()) { // prevents double exponent causing IOOBE
 490 |                     throw new NumberFormatException(str + " is not a valid number.");
 491 |                 }
 492 |                 dec = str.substring(decPos + 1, expPos);
 493 |             } else {
 494 |                 dec = str.substring(decPos + 1);
 495 |             }
 496 |             mant = str.substring(0, decPos);
 497 |             numDecimals = dec.length(); // gets number of digits past the decimal to ensure no loss of precision for floating point numbers.
 498 |         } else {
 499 |             if (expPos > -1) {
 500 |                 if (expPos > str.length()) { // prevents double exponent causing IOOBE
 501 |                     throw new NumberFormatException(str + " is not a valid number.");
 502 |                 }
 503 |                 mant = str.substring(0, expPos);
 504 |             } else {
 505 |                 mant = str;
 506 |             }
 507 |             dec = null;
 508 |         }
 509 |         if (!Character.isDigit(lastChar) && lastChar != '.') {
 510 |             if (expPos > -1 && expPos < str.length() - 1) {
 511 |                 exp = str.substring(expPos + 1, str.length() - 1);
 512 |             } else {
 513 |                 exp = null;
 514 |             }
 515 |             //Requesting a specific type..
 516 |             final String numeric = str.substring(0, str.length() - 1);
 517 |             final boolean allZeros = isAllZeros(mant) && isAllZeros(exp);
 518 |             switch (lastChar) {
 519 |                 case 'l' :
 520 |                 case 'L' :
 521 |                     if (dec == null
 522 |                         && exp == null
 523 |                         && (numeric.charAt(0) == '-' && isDigits(numeric.substring(1)) || isDigits(numeric))) {
 524 |                         try {
 525 |                             return createLong(numeric);
 526 |                         } catch (final NumberFormatException nfe) { // NOPMD
 527 |                             // Too big for a long
 528 |                         }
 529 |                         return createBigInteger(numeric);
 530 | 
 531 |                     }
 532 |                     throw new NumberFormatException(str + " is not a valid number.");
 533 |                 case 'f' :
 534 |                 case 'F' :
 535 |                     try {
 536 |                         final Float f = NumberUtils.createFloat(numeric);
 537 |                         if (!(f.isInfinite() || (f.floatValue() == 0.0F && !allZeros))) {
 538 |                             //If it's too big for a float or the float value = 0 and the string
 539 |                             //has non-zeros in it, then float does not have the precision we want
 540 |                             return f;
 541 |                         }
 542 | 
 543 |                     } catch (final NumberFormatException nfe) { // NOPMD
 544 |                         // ignore the bad number
 545 |                     }
 546 |                     //$FALL-THROUGH$
 547 |                 case 'd' :
 548 |                 case 'D' :
 549 |                     try {
 550 |                         final Double d = NumberUtils.createDouble(numeric);
 551 |                         if (!(d.isInfinite() || (d.floatValue() == 0.0D && !allZeros))) {
 552 |                             return d;
 553 |                         }
 554 |                     } catch (final NumberFormatException nfe) { // NOPMD
 555 |                         // ignore the bad number
 556 |                     }
 557 |                     try {
 558 |                         return createBigDecimal(numeric);
 559 |                     } catch (final NumberFormatException e) { // NOPMD
 560 |                         // ignore the bad number
 561 |                     }
 562 |                     //$FALL-THROUGH$
 563 |                 default :
 564 |                     throw new NumberFormatException(str + " is not a valid number.");
 565 | 
 566 |             }
 567 |         }
 568 |         //User doesn't have a preference on the return type, so let's start
 569 |         //small and go from there...
 570 |         if (expPos > -1 && expPos < str.length() - 1) {
 571 |             exp = str.substring(expPos + 1, str.length());
 572 |         } else {
 573 |             exp = null;
 574 |         }
 575 |         if (dec == null && exp == null) { // no decimal point and no exponent
 576 |             //Must be an Integer, Long, Biginteger
 577 |             try {
 578 |                 return createInteger(str);
 579 |             } catch (final NumberFormatException nfe) { // NOPMD
 580 |                 // ignore the bad number
 581 |             }
 582 |             try {
 583 |                 return createLong(str);
 584 |             } catch (final NumberFormatException nfe) { // NOPMD
 585 |                 // ignore the bad number
 586 |             }
 587 |             return createBigInteger(str);
 588 |         }
 589 | 
 590 |         //Must be a Float, Double, BigDecimal
 591 |         final boolean allZeros = isAllZeros(mant) && isAllZeros(exp);
 592 |         try {
 593 |             if(numDecimals <= 7){// If number has 7 or fewer digits past the decimal point then make it a float
 594 |                 final Float f = createFloat(str);
 595 |                 if (!(f.isInfinite() || (f.floatValue() == 0.0F && !allZeros))) {
 596 |                     return f;
 597 |                 }
 598 |             }
 599 |         } catch (final NumberFormatException nfe) { // NOPMD
 600 |             // ignore the bad number
 601 |         }
 602 |         try {
 603 |             if(numDecimals <= 16){// If number has between 8 and 16 digits past the decimal point then make it a double
 604 |                 final Double d = createDouble(str);
 605 |                 if (!(d.isInfinite() || (d.doubleValue() == 0.0D && !allZeros))) {
 606 |                     return d;
 607 |                 }
 608 |             }
 609 |         } catch (final NumberFormatException nfe) { // NOPMD
 610 |             // ignore the bad number
 611 |         }
 612 | 
 613 |         return createBigDecimal(str);
 614 |     }
```

**Raw Git Diff:**
```diff
diff --git aa/src/main/java/org/apache/commons/lang3/math/NumberUtils.java bb/src/main/java/org/apache/commons/lang3/math/NumberUtils.java
index 1e6ccdc..70b8d64 100644
--- aa/src/main/java/org/apache/commons/lang3/math/NumberUtils.java
+++ bb/src/main/java/org/apache/commons/lang3/math/NumberUtils.java
@@ -464,11 +464,20 @@ public class NumberUtils {
             }
         }
         if (pfxLen > 0) { // we have a hex number
+            char firstSigDigit = 0; // strip leading zeroes
+            for(int i = pfxLen; i < str.length(); i++) {
+                firstSigDigit = str.charAt(i);
+                if (firstSigDigit == '0') { // count leading zeroes
+                    pfxLen++;
+                } else {
+                    break;
+                }
+            }
             final int hexDigits = str.length() - pfxLen;
-            if (hexDigits > 16) { // too many for Long
+            if (hexDigits > 16 || (hexDigits == 16 && firstSigDigit > '7')) { // too many for Long
                 return createBigInteger(str);
             }
-            if (hexDigits > 8) { // too many for an int
+            if (hexDigits > 8 || (hexDigits == 8 && firstSigDigit > '7')) { // too many for an int
                 return createLong(str);
             }
             return createInteger(str);
```

**Normalized GumTree Edit Script:**
```text
File: src/main/java/org/apache/commons/lang3/math/NumberUtils.java
Enclosing Method: createNumber
AST Edit Operations (10):
  1. INSERT VariableDeclarationStatement into Block :: `char firstSigDigit = 0;` [pre-fix: inserted before line 467]
  2. INSERT ForStatement into Block :: `for(int i = pfxLen; i < str.length(); i++) { firstSigDigit = str.charAt(i); if (firstSigDigit == '0') { // count leading zeroes pfxLen++; } else { break; } }` [pre-fix: inserted before line 467]
  3. INSERT InfixExpression into IfStatement :: `hexDigits > 16 || (hexDigits == 16 && firstSigDigit > '7')` [pre-fix line 468]
  4. INSERT InfixExpression into IfStatement :: `hexDigits > 8 || (hexDigits == 8 && firstSigDigit > '7')` [pre-fix line 471]
  5. MOVE InfixExpression into InfixExpression :: `hexDigits > 16` [pre-fix line 468]
  6. INSERT INFIX_EXPRESSION_OPERATOR(||) into InfixExpression [pre-fix line 468]
  7. INSERT ParenthesizedExpression into InfixExpression :: `(hexDigits == 16 && firstSigDigit > '7')` [pre-fix line 468]
  8. MOVE InfixExpression into InfixExpression :: `hexDigits > 8` [pre-fix line 471]
  9. INSERT INFIX_EXPRESSION_OPERATOR(||) into InfixExpression [pre-fix line 471]
  10. INSERT ParenthesizedExpression into InfixExpression :: `(hexDigits == 8 && firstSigDigit > '7')` [pre-fix line 471]
```

#### Control (`raw_diff`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** None
- **Harness Oracle Outcome:** `VALID_EXCEPTION` (harness_prefix_failure_type=`sut_runtime_exception`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.math;

import org.junit.Test;
import static org.junit.Assert.*;

/**
 * BRT for CASE_AD630962: createNumber should choose BigInteger/Long based on
 * significant hex digits (ignoring leading zeros) and sign bit.
 */
public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // 0x80000000 is 2147483648, which does not fit in a signed 32-bit int.
        // Correct behavior: return a Long (not an Integer).
        Number n1 = NumberUtils.createNumber("0x80000000");
        assertTrue("Expected a Long for 0x80000000 (does not fit in Integer)", n1 instanceof Long);
        assertEquals(2147483648L, n1.longValue());

        // 0x8000000000000000 is 9223372036854775808, which does not fit in a signed 64-bit long.
        // Correct behavior: return a BigInteger (not a Long).
        Number n2 = NumberUtils.createNumber("0x8000000000000000");
        assertTrue("Expected a BigInteger for 0x8000000000000000 (does not fit in Long)", n2 instanceof java.math.BigInteger);
        assertEquals(new java.math.BigInteger("8000000000000000", 16), n2);

        // Leading zeros should not force BigInteger: still too big for int, so Long.
        Number n3 = NumberUtils.createNumber("0x0000000080000000");
        assertTrue("Expected a Long for 0x0000000080000000 (leading zeros ignored)", n3 instanceof Long);
        assertEquals(2147483648L, n3.longValue());
    }
}
```

#### Treatment (`ast_edit`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** None
- **Harness Oracle Outcome:** `FAIL_FAIL` (harness_prefix_failure_type=`assertion_failure`, details=`junit.framework.AssertionFailedError: Expected an Integer for 0x0000000080000000 but got: class java.lang.Long`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.math;

import org.junit.Test;
import static org.junit.Assert.*;

/**
 * BRT for createNumber hex boundary handling with leading zeros.
 */
public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // 0x80000000 is Integer.MIN_VALUE when interpreted as signed 32-bit.
        // With leading zeros, the buggy code counts hexDigits including the leading zeros
        // and incorrectly promotes to Long.
        Number n = NumberUtils.createNumber("0x0000000080000000");

        // Correct behavior: should fit in Integer (same as 0x80000000) despite leading zeros.
        assertTrue("Expected an Integer for 0x0000000080000000 but got: " + n.getClass(), n instanceof Integer);
        assertEquals(Integer.MIN_VALUE, n.intValue());
    }
}
```

### Lang-5 (`CASE_B199F671`)

**Pre-Fix Enclosing Method (`toLocale`, lines 88-128; inlined in both conditions: True):**
```java
  88 |     public static Locale toLocale(final String str) {
  89 |         if (str == null) {
  90 |             return null;
  91 |         }
  92 |         final int len = str.length();
  93 |         if (len < 2) {
  94 |             throw new IllegalArgumentException("Invalid locale format: " + str);
  95 |         }
  96 |         final char ch0 = str.charAt(0);
  97 |             final char ch1 = str.charAt(1);
  98 |             if (!Character.isLowerCase(ch0) || !Character.isLowerCase(ch1)) {
  99 |                 throw new IllegalArgumentException("Invalid locale format: " + str);
 100 |             }
 101 |             if (len == 2) {
 102 |                 return new Locale(str);
 103 |             }
 104 |             if (len < 5) {
 105 |                 throw new IllegalArgumentException("Invalid locale format: " + str);
 106 |             }
 107 |             if (str.charAt(2) != '_') {
 108 |                 throw new IllegalArgumentException("Invalid locale format: " + str);
 109 |             }
 110 |             final char ch3 = str.charAt(3);
 111 |             if (ch3 == '_') {
 112 |                 return new Locale(str.substring(0, 2), "", str.substring(4));
 113 |             }
 114 |             final char ch4 = str.charAt(4);
 115 |             if (!Character.isUpperCase(ch3) || !Character.isUpperCase(ch4)) {
 116 |                 throw new IllegalArgumentException("Invalid locale format: " + str);
 117 |             }
 118 |             if (len == 5) {
 119 |                 return new Locale(str.substring(0, 2), str.substring(3, 5));
 120 |             }
 121 |             if (len < 7) {
 122 |                 throw new IllegalArgumentException("Invalid locale format: " + str);
 123 |             }
 124 |             if (str.charAt(5) != '_') {
 125 |                 throw new IllegalArgumentException("Invalid locale format: " + str);
 126 |             }
 127 |             return new Locale(str.substring(0, 2), str.substring(3, 5), str.substring(6));
 128 |     }
```

**Raw Git Diff:**
```diff
diff --git aa/src/main/java/org/apache/commons/lang3/LocaleUtils.java bb/src/main/java/org/apache/commons/lang3/LocaleUtils.java
index bc779d0..a7a6051 100644
--- aa/src/main/java/org/apache/commons/lang3/LocaleUtils.java
+++ bb/src/main/java/org/apache/commons/lang3/LocaleUtils.java
@@ -94,6 +94,26 @@ public class LocaleUtils {
             throw new IllegalArgumentException("Invalid locale format: " + str);
         }
         final char ch0 = str.charAt(0);
+        if (ch0 == '_') {
+            if (len < 3) {
+                throw new IllegalArgumentException("Invalid locale format: " + str);
+            }
+            final char ch1 = str.charAt(1);
+            final char ch2 = str.charAt(2);
+            if (!Character.isUpperCase(ch1) || !Character.isUpperCase(ch2)) {
+                throw new IllegalArgumentException("Invalid locale format: " + str);
+            }
+            if (len == 3) {
+                return new Locale("", str.substring(1, 3));
+            }
+            if (len < 5) {
+                throw new IllegalArgumentException("Invalid locale format: " + str);
+            }
+            if (str.charAt(3) != '_') {
+                throw new IllegalArgumentException("Invalid locale format: " + str);
+            }
+            return new Locale("", str.substring(1, 3), str.substring(4));
+        } else {
             final char ch1 = str.charAt(1);
             if (!Character.isLowerCase(ch0) || !Character.isLowerCase(ch1)) {
                 throw new IllegalArgumentException("Invalid locale format: " + str);
@@ -125,6 +145,7 @@ public class LocaleUtils {
                 throw new IllegalArgumentException("Invalid locale format: " + str);
             }
             return new Locale(str.substring(0, 2), str.substring(3, 5), str.substring(6));
+        }
     }
 
     //-----------------------------------------------------------------------
```

**Normalized GumTree Edit Script:**
```text
File: src/main/java/org/apache/commons/lang3/LocaleUtils.java
Enclosing Method: toLocale
AST Edit Operations (9):
  1. INSERT Block into MethodDeclaration :: `{ if (str == null) { return null; } final int len = str.length(); if (len < 2) { throw new IllegalArgumentException("Invalid locale format: " + str); } final...` [pre-fix: inserted before line 97]
  2. MOVE IfStatement into Block :: `if (str == null) { return null; }` [pre-fix lines 89-91]
  3. MOVE VariableDeclarationStatement into Block :: `final int len = str.length();` [pre-fix line 92]
  4. MOVE IfStatement into Block :: `if (len < 2) { throw new IllegalArgumentException("Invalid locale format: " + str); }` [pre-fix lines 93-95]
  5. MOVE VariableDeclarationStatement into Block :: `final char ch0 = str.charAt(0);` [pre-fix line 96]
  6. INSERT IfStatement into Block :: `if (ch0 == '_') { if (len < 3) { throw new IllegalArgumentException("Invalid locale format: " + str); } final char ch1 = str.charAt(1); final char ch2 = str....` [pre-fix: inserted before line 97]
  7. INSERT InfixExpression into IfStatement :: `ch0 == '_'` [pre-fix: inserted before line 97]
  8. INSERT Block into IfStatement :: `{ if (len < 3) { throw new IllegalArgumentException("Invalid locale format: " + str); } final char ch1 = str.charAt(1); final char ch2 = str.charAt(2); if (!...` [pre-fix: inserted before line 97]
  9. MOVE Block into IfStatement :: `{ if (str == null) { return null; } final int len = str.length(); if (len < 2) { throw new IllegalArgumentException("Invalid locale format: " + str); } final...` [pre-fix lines 88-128]
```

#### Control (`raw_diff`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** None
- **Harness Oracle Outcome:** `VALID_EXCEPTION` (harness_prefix_failure_type=`sut_runtime_exception`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3;

import static org.junit.Assert.*;

import java.util.Locale;

import org.junit.Test;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // Locales of the form "_CC" (no language, only country) are valid in Java
        // and should be parsed by LocaleUtils.toLocale.
        Locale locale = LocaleUtils.toLocale("_US");
        assertNotNull(locale);
        assertEquals("", locale.getLanguage());
        assertEquals("US", locale.getCountry());
        assertEquals("", locale.getVariant());

        // Also support "_CC_VARIANT".
        Locale localeWithVariant = LocaleUtils.toLocale("_US_POSIX");
        assertNotNull(localeWithVariant);
        assertEquals("", localeWithVariant.getLanguage());
        assertEquals("US", localeWithVariant.getCountry());
        assertEquals("POSIX", localeWithVariant.getVariant());
    }
}
```

#### Treatment (`ast_edit`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** None
- **Harness Oracle Outcome:** `VALID_EXCEPTION` (harness_prefix_failure_type=`sut_runtime_exception`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3;

import org.junit.Test;
import java.util.Locale;

import static org.junit.Assert.*;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // Locales with a leading underscore are valid in Java and represent a locale with no language.
        // Example: "_GB" means country=GB with empty language.
        Locale locale = LocaleUtils.toLocale("_GB");
        assertNotNull(locale);
        assertEquals("", locale.getLanguage());
        assertEquals("GB", locale.getCountry());
        assertEquals("", locale.getVariant());
    }
}
```
