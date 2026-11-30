class House {
    private static final String[] CHARACTERS = {
        "house that Jack built.",
        "malt",
        "rat",
        "cat",
        "dog",
        "cow with the crumpled horn",
        "maiden all forlorn",
        "man all tattered and torn",
        "priest all shaven and shorn",
        "rooster that crowed in the morn",
        "farmer sowing his corn",
        "horse and the hound and the horn"
    };

    private static final String[] ACTIONS = {
        "lay in",
        "ate",
        "killed",
        "worried",
        "tossed",
        "milked",
        "kissed",
        "married",
        "woke",
        "kept",
        "belonged to"
    };

    // Invariant: The cumulative rhyme begins with the subject introduced in the current verse
    // (at index verseNumber - 1), followed by preceding subjects and their connecting actions
    // chained in reverse order down to the foundation ("house that Jack built." at index 0).
    String verse(int verseNumber) {
        int subjectIndex = verseNumber - 1;
        StringBuilder verseBuilder = new StringBuilder();
        verseBuilder.append("This is the ").append(CHARACTERS[subjectIndex]);

        for (int clauseIndex = subjectIndex - 1; clauseIndex >= 0; clauseIndex--) {
            verseBuilder.append(" that ")
                        .append(ACTIONS[clauseIndex])
                        .append(" the ")
                        .append(CHARACTERS[clauseIndex]);
        }

        return verseBuilder.toString();
    }

    String verses(int startVerse, int endVerse) {
        int verseCount = endVerse - startVerse + 1;
        String[] renderedVerses = new String[verseCount];

        for (int currentVerse = startVerse; currentVerse <= endVerse; currentVerse++) {
            renderedVerses[currentVerse - startVerse] = verse(currentVerse);
        }

        return String.join("\n", renderedVerses);
    }

    String sing() {
        return verses(1, 12);
    }
}
