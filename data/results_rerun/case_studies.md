# Qualitative Case Studies

## AST-Only Wins (`ast_valid and not raw_valid`)

### Lang-10 (`CASE_FD437D91`)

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
  1. DELETE VariableDeclarationStatement :: `boolean wasWhite= false;`
  2. DELETE IfStatement :: `if(Character.isWhitespace(c)) { if(!wasWhite) { wasWhite= true; regex.append("\\s*+"); } continue; }`
  3. DELETE ExpressionStatement :: `wasWhite= false;`
```

#### Control (`raw_diff`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** `src/main/java/org/apache/commons/lang3/time/FastDateParser.java`
- **Harness Oracle Outcome:** `FAIL_FAIL` (harness_prefix_failure_type=`sut_runtime_exception`, details=`java.text.ParseException: Unparseable date: "202401" does not match (\p{IsNd}++) (\p{IsNd}++)`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.time;

import org.junit.Test;
import static org.junit.Assert.*;

import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() throws Exception {
        // Pattern contains a literal space between yyyy and MM.
        // Correct behavior (post-fix): the space should be treated literally, not as "\\s*+".
        FastDateParser parser = new FastDateParser("yyyy MM", TimeZone.getTimeZone("UTC"), Locale.US);

        // Input without a space should NOT parse successfully.
        Date parsed = parser.parse("202401");
        assertNull("Literal space in pattern must not match empty input; parser should return null", parsed);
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

import java.lang.reflect.Method;

import static org.junit.Assert.*;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() throws Exception {
        // escapeRegex used to collapse any run of whitespace into the regex token "\\s*+".
        // The bug fix removes this behavior; whitespace should be treated literally (and escaped if needed).
        Method m = FastDateParser.class.getDeclaredMethod("escapeRegex", StringBuilder.class, String.class, boolean.class);
        m.setAccessible(true);

        StringBuilder out = new StringBuilder();
        m.invoke(null, out, "a  b", false); // two spaces between a and b

        // Expected (post-fix): whitespace is preserved literally, not converted to \\s*+
        assertEquals("a  b", out.toString());
    }
}
```

### Lang-22 (`CASE_3BED5016`)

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
  1. INSERT IfStatement into Block :: `if ((u == 0) || (v == 0)) { if ((u == Integer.MIN_VALUE) || (v == Integer.MIN_VALUE)) { throw new ArithmeticException("overflow: gcd is 2^31"); } return Math...`
  2. UPDATE INFIX_EXPRESSION_OPERATOR: `<=` -> `==`
  3. UPDATE INFIX_EXPRESSION_OPERATOR: `<=` -> `==`
```

#### Control (`raw_diff`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** `src/main/java/org/apache/commons/lang3/math/Fraction.java`
- **Harness Oracle Outcome:** `FAIL_FAIL` (harness_prefix_failure_type=`assertion_failure`, details=`junit.framework.AssertionFailedError: expected:<0/[1]> but was:<0/[2]>`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.math;

import org.junit.Test;
import static org.junit.Assert.*;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // Creating a fraction with numerator 0 should reduce to 0/1.
        // Pre-fix, greatestCommonDivisor(0, denominator) incorrectly returns 1,
        // so 0/2 stays as 0/2 instead of being reduced.
        Fraction f = Fraction.getFraction(0, 2);
        assertEquals("0/1", f.toString());
        assertEquals(0, f.getNumerator());
        assertEquals(1, f.getDenominator());
    }
}
```

#### Treatment (`ast_edit`)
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
        // The gcd implementation is private; invoke it reflectively.
        Method m = Fraction.class.getDeclaredMethod("greatestCommonDivisor", int.class, int.class);
        m.setAccessible(true);

        // Correct behavior (post-fix): gcd(0, 2) should be 2 (not 1).
        // Pre-fix code incorrectly returns 1 because it treats abs(u) <= 1 as a shortcut.
        int result = (Integer) m.invoke(null, 0, 2);
        assertEquals("gcd(0, 2) should be 2", 2, result);
    }
}
```

## Raw-Only Wins (`raw_valid and not ast_valid`)

### Lang-19 (`CASE_D83C7152`)

**Raw Git Diff:**
```diff
diff --git aa/src/main/java/org/apache/commons/lang3/text/translate/NumericEntityUnescaper.java bb/src/main/java/org/apache/commons/lang3/text/translate/NumericEntityUnescaper.java
index 68891ac..3d4c238 100644
--- aa/src/main/java/org/apache/commons/lang3/text/translate/NumericEntityUnescaper.java
+++ bb/src/main/java/org/apache/commons/lang3/text/translate/NumericEntityUnescaper.java
@@ -37,7 +37,7 @@ public class NumericEntityUnescaper extends CharSequenceTranslator {
     public int translate(CharSequence input, int index, Writer out) throws IOException {
         int seqEnd = input.length();
         // Uses -2 to ensure there is something after the &#
-        if(input.charAt(index) == '&' && index < seqEnd - 1 && input.charAt(index + 1) == '#') {
+        if(input.charAt(index) == '&' && index < seqEnd - 2 && input.charAt(index + 1) == '#') {
             int start = index + 2;
             boolean isHex = false;
 
@@ -47,11 +47,16 @@ public class NumericEntityUnescaper extends CharSequenceTranslator {
                 isHex = true;
 
                 // Check there's more than just an x after the &#
+                if(start == seqEnd) {
+                    return 0;
+                }
             }
 
             int end = start;
             // Note that this supports character codes without a ; on the end
-            while(input.charAt(end) != ';') 
+            while(end < seqEnd && ( (input.charAt(end) >= '0' && input.charAt(end) <= '9') ||
+                                    (input.charAt(end) >= 'a' && input.charAt(end) <= 'f') ||
+                                    (input.charAt(end) >= 'A' && input.charAt(end) <= 'F') ) )
             {
                 end++;
             }
@@ -76,8 +81,9 @@ public class NumericEntityUnescaper extends CharSequenceTranslator {
                 out.write(entityValue);
             }
 
+            boolean semiNext = (end != seqEnd) && (input.charAt(end) == ';');
 
-            return 2 + (end - start) + (isHex ? 1 : 0) + 1;
+            return 2 + (end - start) + (isHex ? 1 : 0) + (semiNext ? 1 : 0);
         }
         return 0;
     }
```

**Normalized GumTree Edit Script:**
```text
File: src/main/java/org/apache/commons/lang3/text/translate/NumericEntityUnescaper.java
Enclosing Method: translate
AST Edit Operations (23):
  1. INSERT VariableDeclarationStatement into Block :: `boolean semiNext = (end != seqEnd) && (input.charAt(end) == ';');`
  2. INSERT InfixExpression into WhileStatement :: `end < seqEnd && ( (input.charAt(end) >= '0' && input.charAt(end) <= '9') || (input.charAt(end) >= 'a' && input.charAt(end) <= 'f') || (input.charAt(end) >= '...`
  3. INSERT IfStatement into Block :: `if(start == seqEnd) { return 0; }`
  4. INSERT InfixExpression into InfixExpression :: `end < seqEnd`
  5. INSERT INFIX_EXPRESSION_OPERATOR(&&) into InfixExpression
  6. INSERT ParenthesizedExpression into InfixExpression :: `( (input.charAt(end) >= '0' && input.charAt(end) <= '9') || (input.charAt(end) >= 'a' && input.charAt(end) <= 'f') || (input.charAt(end) >= 'A' && input.char...`
  7. INSERT ParenthesizedExpression into InfixExpression :: `(semiNext ? 1 : 0)`
  8. UPDATE NumberLiteral: `1` -> `2`
  9. INSERT InfixExpression into ParenthesizedExpression :: `(input.charAt(end) >= '0' && input.charAt(end) <= '9') || (input.charAt(end) >= 'a' && input.charAt(end) <= 'f') || (input.charAt(end) >= 'A' && input.charAt...`
  10. INSERT ConditionalExpression into ParenthesizedExpression :: `semiNext ? 1 : 0`
  11. INSERT ParenthesizedExpression into InfixExpression :: `(input.charAt(end) >= '0' && input.charAt(end) <= '9')`
  12. INSERT INFIX_EXPRESSION_OPERATOR(||) into InfixExpression
  13. INSERT ParenthesizedExpression into InfixExpression :: `(input.charAt(end) >= 'a' && input.charAt(end) <= 'f')`
  14. INSERT ParenthesizedExpression into InfixExpression :: `(input.charAt(end) >= 'A' && input.charAt(end) <= 'F')`
  15. INSERT SimpleName(semiNext) into ConditionalExpression
  16. MOVE NumberLiteral(1) into ConditionalExpression
  17. INSERT NumberLiteral(0) into ConditionalExpression
  18. INSERT InfixExpression into ParenthesizedExpression :: `input.charAt(end) >= 'a' && input.charAt(end) <= 'f'`
  19. MOVE InfixExpression into InfixExpression :: `input.charAt(end) != ';'`
  20. INSERT INFIX_EXPRESSION_OPERATOR(&&) into InfixExpression
  21. INSERT InfixExpression into InfixExpression :: `input.charAt(end) <= 'f'`
  22. UPDATE INFIX_EXPRESSION_OPERATOR: `!=` -> `>=`
  23. UPDATE CharacterLiteral: `';'` -> `'a'`
```

#### Control (`raw_diff`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** None
- **Harness Oracle Outcome:** `VALID_ASSERTION` (harness_prefix_failure_type=`assertion_failure`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.text.translate;

import org.junit.Test;
import static org.junit.Assert.*;

import java.io.StringWriter;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() throws Exception {
        NumericEntityUnescaper unescaper = new NumericEntityUnescaper();
        String input = "&#"; // incomplete numeric entity
        StringWriter out = new StringWriter();

        // Correct behavior: should not throw and should report no translation.
        int consumed;
        try {
            consumed = unescaper.translate(input, 0, out);
        } catch (IndexOutOfBoundsException ex) {
            fail("translate should not throw IndexOutOfBoundsException for incomplete entity '&#'");
            return;
        }

        assertEquals("No characters should be consumed for incomplete entity", 0, consumed);
        assertEquals("Output should remain unchanged", "", out.toString());
    }
}
```

#### Treatment (`ast_edit`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** None
- **Harness Oracle Outcome:** `VALID_EXCEPTION` (harness_prefix_failure_type=`sut_runtime_exception`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.text.translate;

import org.junit.Test;
import static org.junit.Assert.*;

import java.io.StringWriter;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() throws Exception {
        NumericEntityUnescaper unescaper = new NumericEntityUnescaper();
        StringWriter out = new StringWriter();

        // Input contains a numeric entity without a trailing semicolon.
        // Correct behavior: translate should consume "&#65" and write 'A', returning 4.
        int consumed = unescaper.translate("&#65", 0, out);

        assertEquals("A", out.toString());
        assertEquals(4, consumed);
    }
}
```

### Lang-24 (`CASE_6BCE5AE7`)

**Raw Git Diff:**
```diff
diff --git aa/src/main/java/org/apache/commons/lang3/math/NumberUtils.java bb/src/main/java/org/apache/commons/lang3/math/NumberUtils.java
index 4a1d845..d9b3c6d 100644
--- aa/src/main/java/org/apache/commons/lang3/math/NumberUtils.java
+++ bb/src/main/java/org/apache/commons/lang3/math/NumberUtils.java
@@ -1410,7 +1410,7 @@ public class NumberUtils {
             if (chars[i] == 'l'
                 || chars[i] == 'L') {
                 // not allowing L with an exponent or decimal point
-                return foundDigit && !hasExp;
+                return foundDigit && !hasExp && !hasDecPoint;
             }
             // last character is illegal
             return false;
```

**Normalized GumTree Edit Script:**
```text
File: src/main/java/org/apache/commons/lang3/math/NumberUtils.java
Enclosing Method: isNumber
AST Edit Operations (1):
  1. INSERT PrefixExpression into InfixExpression :: `!hasDecPoint`
```

#### Control (`raw_diff`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** None
- **Harness Oracle Outcome:** `VALID_ASSERTION` (harness_prefix_failure_type=`assertion_failure`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.math;

import org.junit.Test;
import static org.junit.Assert.*;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // A long type qualifier ('L') must not be allowed when a decimal point is present.
        // Pre-fix behavior incorrectly returns true for "1.L" (and similar),
        // while the fixed behavior should return false.
        assertFalse("Long qualifier should be rejected when a decimal point is present", NumberUtils.isNumber("1.L"));
    }
}
```

#### Treatment (`ast_edit`)
- **Retries (`run_test` attempts):** 5
- **`get_context` files requested:** None
- **Harness Oracle Outcome:** `PREFIX_PASS` (harness_prefix_failure_type=`none`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.math;

import org.junit.Test;
import static org.junit.Assert.*;

public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // A decimal point is allowed before the exponent, but not after it.
        // "1.2E3.D" must be rejected.
        // Pre-fix bug: the last-character handling for type qualifiers incorrectly
        // accepts 'D' even when the number ends with a '.' after an exponent.
        assertFalse("Type qualifier should not make an invalid exponent-decimal number valid",
                NumberUtils.isNumber("1.2E3.D"));
    }
}
```

## Shared Failures (`not ast_valid and not raw_valid`)

### Lang-1 (`CASE_AD630962`)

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
  1. INSERT VariableDeclarationStatement into Block :: `char firstSigDigit = 0;`
  2. INSERT ForStatement into Block :: `for(int i = pfxLen; i < str.length(); i++) { firstSigDigit = str.charAt(i); if (firstSigDigit == '0') { // count leading zeroes pfxLen++; } else { break; } }`
  3. INSERT InfixExpression into IfStatement :: `hexDigits > 16 || (hexDigits == 16 && firstSigDigit > '7')`
  4. INSERT InfixExpression into IfStatement :: `hexDigits > 8 || (hexDigits == 8 && firstSigDigit > '7')`
  5. MOVE InfixExpression into InfixExpression :: `hexDigits > 16`
  6. INSERT INFIX_EXPRESSION_OPERATOR(||) into InfixExpression
  7. INSERT ParenthesizedExpression into InfixExpression :: `(hexDigits == 16 && firstSigDigit > '7')`
  8. MOVE InfixExpression into InfixExpression :: `hexDigits > 8`
  9. INSERT INFIX_EXPRESSION_OPERATOR(||) into InfixExpression
  10. INSERT ParenthesizedExpression into InfixExpression :: `(hexDigits == 8 && firstSigDigit > '7')`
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
 * BRT for CASE_AD630962: createNumber should choose BigInteger/Long for hex values
 * that overflow signed int/long even when the number of hex digits is exactly 8/16.
 */
public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // 0x80000000 has exactly 8 hex digits but does not fit in a signed int.
        // Correct behavior: return a Long (2147483648L), not an Integer (-2147483648).
        Number n = NumberUtils.createNumber("0x80000000");
        assertTrue("Expected a Long for 0x80000000", n instanceof Long);
        assertEquals(2147483648L, n.longValue());

        // Also check the 16-hex-digit boundary for long overflow.
        // 0x8000000000000000 has exactly 16 hex digits but does not fit in signed long.
        // Correct behavior: return a BigInteger.
        Number n2 = NumberUtils.createNumber("0x8000000000000000");
        assertTrue("Expected a BigInteger for 0x8000000000000000", n2 instanceof java.math.BigInteger);
        assertEquals(new java.math.BigInteger("8000000000000000", 16), n2);
    }
}
```

#### Treatment (`ast_edit`)
- **Retries (`run_test` attempts):** 1
- **`get_context` files requested:** None
- **Harness Oracle Outcome:** `VALID_EXCEPTION` (harness_prefix_failure_type=`sut_runtime_exception`)
- **Final Candidate Test:**
```java
package org.apache.commons.lang3.math;

import org.junit.Test;
import static org.junit.Assert.*;

/**
 * BRT for CASE_AD630962: createNumber should choose BigInteger/Long for hex values
 * that overflow signed int/long boundaries even when digit count equals the limit.
 */
public class AgentGeneratedBRTTest {

    @Test
    public void testReproduceBug() {
        // 0x80000000 is 8 hex digits but does not fit in signed int.
        Number n = NumberUtils.createNumber("0x80000000");
        assertTrue("Expected a Long for 0x80000000 (does not fit in Integer)", n instanceof Long);
        assertEquals(2147483648L, n.longValue());

        // 0x8000000000000000 is 16 hex digits but does not fit in signed long.
        Number n2 = NumberUtils.createNumber("0x8000000000000000");
        assertTrue("Expected a BigInteger for 0x8000000000000000 (does not fit in Long)", n2 instanceof java.math.BigInteger);
        assertEquals("9223372036854775808", n2.toString());
    }
}
```

### Lang-5 (`CASE_B199F671`)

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
  1. INSERT Block into MethodDeclaration :: `{ if (str == null) { return null; } final int len = str.length(); if (len < 2) { throw new IllegalArgumentException("Invalid locale format: " + str); } final...`
  2. MOVE IfStatement into Block :: `if (str == null) { return null; }`
  3. MOVE VariableDeclarationStatement into Block :: `final int len = str.length();`
  4. MOVE IfStatement into Block :: `if (len < 2) { throw new IllegalArgumentException("Invalid locale format: " + str); }`
  5. MOVE VariableDeclarationStatement into Block :: `final char ch0 = str.charAt(0);`
  6. INSERT IfStatement into Block :: `if (ch0 == '_') { if (len < 3) { throw new IllegalArgumentException("Invalid locale format: " + str); } final char ch1 = str.charAt(1); final char ch2 = str....`
  7. INSERT InfixExpression into IfStatement :: `ch0 == '_'`
  8. INSERT Block into IfStatement :: `{ if (len < 3) { throw new IllegalArgumentException("Invalid locale format: " + str); } final char ch1 = str.charAt(1); final char ch2 = str.charAt(2); if (!...`
  9. MOVE Block into IfStatement :: `{ if (str == null) { return null; } final int len = str.length(); if (len < 2) { throw new IllegalArgumentException("Invalid locale format: " + str); } final...`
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
        // Locales with no language but with a country are valid in Commons Lang's LocaleUtils.
        // The fixed version supports parsing strings like "_GB" and "_GB_POSIX".
        Locale locale = LocaleUtils.toLocale("_GB");
        assertNotNull(locale);
        assertEquals("", locale.getLanguage());
        assertEquals("GB", locale.getCountry());
        assertEquals("", locale.getVariant());
    }
}
```

#### Treatment (`ast_edit`)
- **Retries (`run_test` attempts):** 5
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
        final Locale locale = LocaleUtils.toLocale("_GB");
        assertNotNull(locale);
        assertEquals("", locale.getLanguage());
        assertEquals("GB", locale.getCountry());
        assertEquals("", locale.getVariant());
    }
}
```
