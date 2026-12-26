"""Inspect the public URLs without publishing any artifacts."""

import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/34dipity/test-compiler"


def gradle(*args: str) -> None:
    java = shutil.which("java")
    if java is None:
        raise RuntimeError("Run the repository checks with Java 21.")
    subprocess.run(
        [java, "-jar", "gradle/wrapper/gradle-wrapper.jar", "--max-workers=2", *args],
        cwd=ROOT,
        timeout=600,
        check=True,
        capture_output=True,
    )


class RepositoryLinks(unittest.TestCase):
    def test_publication_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            init = Path(directory) / "metadata.gradle"
            init.write_text(
                """
gradle.projectsEvaluated {
    def plugin = rootProject.project(':gradle-plugin').gradlePlugin
    new File(initscript.sourceFile.parentFile, 'links').text =
        [plugin.website.get(), plugin.vcsUrl.get()].join('\\n')
}
""",
                encoding="utf-8",
            )
            gradle(
                "--no-configuration-cache",
                "--init-script",
                str(init),
                ":engine:generatePomFileForMavenJavaPublication",
            )
            plugin = (init.parent / "links").read_text(encoding="utf-8").splitlines()
        pom = ET.parse(ROOT / "engine/build/publications/mavenJava/pom-default.xml")
        urls = [pom.findtext("{*}url"), pom.findtext("{*}scm/{*}url"), *plugin]
        self.assertEqual(urls, [REPOSITORY] * 4)

    def test_diagnostic_metadata(self) -> None:
        try:
            gradle(
                ":gradle-plugin:test",
                "--tests",
                "*MixedFixtureFunctionalTest.mixed fixture*",
            )
        except subprocess.CalledProcessError:
            results = ROOT / "gradle-plugin/build/test-results/test"
            for report in results.glob("TEST-*.MixedFixtureFunctionalTest.xml"):
                failure = ET.parse(report).find("testcase/failure")
                if failure is not None and REPOSITORY in failure.get("message", ""):
                    self.fail(failure.get("message"))
            raise
