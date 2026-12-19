"""Issue 296: JVM and Android tests are test files, and a build that does not compile is not a red test."""
import sys
import unittest
from pathlib import Path

from support import V3, Repo

sys.path.insert(0, str(V3 / "plugin"))
from jig import teeth  # noqa: E402

MAIN = "app/src/main/java/p/Foo.kt"
# Stands in for a repo's Gradle wrapper: exit 1 for a failing test, a compile error and an empty filter alike.
GRADLE = """\
test=$(find app/src -name "$1.kt" | head -1)
if [ -z "$test" ]; then
  echo "Execution failed for task ':app:testDebugUnitTest'."
  echo "> No tests found for given includes: [p.$1](--tests filter)"; exit 1
fi
if grep -q helper "$test" && ! grep -q helper app/src/main/java/p/Foo.kt; then
  echo "> Task :app:compileDebugUnitTestKotlin FAILED"
  echo "e: file:///r/$test:3:5 Unresolved reference 'helper'."
  echo "Execution failed for task ':app:compileDebugUnitTestKotlin'."
  echo "> Compilation error. See log for more details"; exit 1
fi
if ! grep -q fixed app/src/main/java/p/Foo.kt; then
  echo "p.$1 > label FAILED"
  echo "    java.lang.AssertionError: expected:<fixed> but was:<broken>"
  echo "Execution failed for task ':app:testDebugUnitTest'."; exit 1
fi
echo "BUILD SUCCESSFUL in 1s"
"""


class JvmTeeth(Repo):
    def prove(self, source_set: str, body: str):
        self.write("gradle.sh", GRADLE)
        self.write(MAIN, "broken\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "app")
        base = self.sha()
        self.write(MAIN, "fixed helper\n")
        self.write(f"app/src/{source_set}/java/p/FooTest.kt", body)
        self.g("add", "-A")
        self.g("commit", "-qm", "fix")
        return self.jig("teeth", "--base", base, "--", "sh", "gradle.sh", "FooTest")

    def test_an_android_instrumented_test_proves_a_fix(self):
        r = self.prove("androidTest", "label\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Jig-Teeth:", r.stdout)

    def test_a_compile_error_on_the_base_is_not_a_red_test(self):
        r = self.prove("test", "label helper\n")
        self.assertBlocked(r, "TEETH_COLLECTION_ERROR")
        self.assertNotIn("Jig-Teeth:", r.stdout)


class JvmTestFiles(unittest.TestCase):
    def test_test_files(self):
        for p in ("app/src/androidTest/java/p/ui/AddEditStep1Test.kt", "app/src/androidTest/java/p/Robot.kt",
                  "app/src/androidTestDebug/kotlin/p/Robot.kt", "src/testFixtures/java/p/Users.java",
                  "src/testDebug/java/p/Rules.kt", "src/integrationTest/resources/seed.sql",
                  "shared/src/commonTest/kotlin/p/Fakes.kt", "app/src/androidTest/AndroidManifest.xml",
                  "app/src/test/java/p/FooTest.kt", "lib/FooTest.java", "FooTests.kt", "src/it/java/p/FooTest.java",
                  "src/FooTest.groovy", "src/FooTest.scala"):
            self.assertIsNotNone(teeth.TEST_FILE_RE.search(p), p)

    def test_product_files(self):
        for p in ("app/src/main/java/p/Latest.kt", "app/src/main/java/p/Contest.java", "lib/Latest.kt", "lib/latest.kt",
                  "app/src/main/java/p/ABTest.kt", "shared/src/commonMain/kotlin/p/SpeedTest.kt",
                  "src/latest/java/p/Feed.java", "src/latest/feed.ts", "src/contest/Entry.ts", "src/testimonials/Card.tsx",
                  "src/attestation/verify.py", "src/speedTest/index.ts", "src/testing/java/p/Kit.java", "lib/FooTest.txt"):
            self.assertIsNone(teeth.TEST_FILE_RE.search(p), p)


class BuildOutput(unittest.TestCase):
    def leg(self, out: str) -> str:
        return teeth.run_leg(Path.cwd(), [sys.executable, "-c", f"print({out!r}); raise SystemExit(1)"])

    def test_a_build_that_does_not_compile(self):
        for out in ("> Task :x\ne: file:///r/Foo.kt:3:5 Unresolved reference 'bar'.",
                    "> Task :x\ne: /r/Foo.kt: (3, 5): Unresolved reference: bar",
                    "* What went wrong:\nExecution failed for task ':app:compileDebugAndroidTestKotlin'.",
                    "FooTest.java:3: error: cannot find symbol\nExecution failed for task ':compileTestJava'.",
                    "Execution failed for task ':app:kspDebugKotlin'.", "Execution failed for task ':app:kaptGenerateStubsDebugKotlin'.",
                    "[INFO] ---\n[ERROR] COMPILATION ERROR : \n[ERROR] /r/FooTest.java:[3,5] cannot find symbol",
                    "# x\n./foo_test.go:5:2: undefined: Bar\nFAIL\tx [build failed]\nFAIL"):
            self.assertEqual(self.leg(out), "collection-error", out)

    def test_a_filter_that_matches_no_test(self):
        for out in ("Execution failed for task ':app:testDebugUnitTest'.\n> No tests found for given includes: [p.FooTest](--tests filter)",
                    "[ERROR] No tests matching pattern \"FooTest\" were executed!", "[ERROR] No tests were executed!"):
            self.assertEqual(self.leg(out), "no-tests", out)

    def test_a_failing_test_stays_an_assertion(self):
        for out in ("p.FooTest > a FAILED\n    java.lang.AssertionError\nExecution failed for task ':app:testDebugUnitTest'.",
                    "p.FooTest > a FAILED\nExecution failed for task ':app:connectedDebugAndroidTest'.",
                    "p.CompilerTest > compileFails FAILED\nexpected: <Compilation error> but was: <ok>\nExecution failed for task ':test'.",
                    "e: 2.718\nAssertionError", "[ERROR] FooTest.a:12 expected:<1> but was:<2>\n[ERROR] There are test failures.",
                    "--- FAIL: TestFoo (0.00s)\n    foo_test.go:5: got 1, want 2\nFAIL\nFAIL\tx\t0.2s"):
            self.assertEqual(self.leg(out), "assertion", out)


if __name__ == "__main__":
    unittest.main()
