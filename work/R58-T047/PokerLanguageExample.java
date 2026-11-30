import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public class PokerLanguageExample {
    public static void runNormal() {
        List<String> bestHands = new ArrayList<>();
        bestHands.add("4D 5S 6S 8D 3C");
        System.out.println("Initial bestHands: " + bestHands);

        bestHands.set(0, "3S 4S 5D 6H JH");
        System.out.println("After set(0, ...): " + bestHands);

        bestHands.add("3H 4H 5C 6C JD");
        System.out.println("After add(...): " + bestHands);
    }

    public static void runPitfall() {
        List<String> fixedHands = Arrays.asList("4D 5S 6S 8D 3C", "2S 4C 7S 9H 10H");
        try {
            fixedHands.add("3S 4S 5D 6H JH");
        } catch (UnsupportedOperationException e) {
            System.out.println("Calling add() on Arrays.asList(...) threw: " + e.getClass().getName());
        }

        List<String> singleHand = Collections.singletonList("4S 5S 7H 8D JC");
        try {
            singleHand.set(0, "AS KS QS JS 10S");
        } catch (UnsupportedOperationException e) {
            System.out.println("Calling set() on Collections.singletonList(...) threw: " + e.getClass().getName());
        }
    }

    public static void main(String[] args) {
        String mode = args.length > 0 ? args[0] : "all";
        switch (mode) {
            case "normal" -> runNormal();
            case "pitfall" -> runPitfall();
            case "all" -> {
                runNormal();
                runPitfall();
            }
            default -> throw new IllegalArgumentException("Unknown mode: " + mode);
        }
    }
}
