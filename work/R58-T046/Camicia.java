import java.util.List;

/**
 * Alternative Camicia simulation using:
 * 1. Integer penalty encoding (0 for number cards 2..10, 1..4 for J/Q/K/A).
 * 2. Fixed-capacity primitive int[] circular ring buffers for decks and pile.
 * 3. Floyd's Tortoise and Hare cycle detection in O(N) space without a HashSet.
 */
public class Camicia {

    private static final String STATUS_FINISHED = "finished";
    private static final String STATUS_LOOP = "loop";

    static CamiciaResult simulateGame(List<String> playerA, List<String> playerB) {
        int totalCards = playerA.size() + playerB.size();
        int[] encodedA = encodeDeck(playerA);
        int[] encodedB = encodeDeck(playerB);

        GameState tortoise = new GameState(encodedA, encodedB, totalCards);
        GameState hare = new GameState(encodedA, encodedB, totalCards);

        // Phase 1: Detect whether the game finishes or enters a cycle.
        while (true) {
            tortoise.stepRound();
            if (hare.stepRound() || hare.stepRound()) {
                return new CamiciaResult(STATUS_FINISHED, hare.cardsPlayed, hare.tricksCount);
            }
            if (tortoise.sameDeckState(hare)) {
                break;
            }
        }

        // Phase 2: Find the first state in the cycle (index mu).
        tortoise.reset(encodedA, encodedB);
        while (!tortoise.sameDeckState(hare)) {
            tortoise.stepRound();
            hare.stepRound();
        }

        // Phase 3: Advance one cycle length (lambda) from mu to reach the first repeated state (mu + lambda).
        hare.copyCountersAndTurnFrom(tortoise);
        do {
            hare.stepRound();
        } while (!hare.sameDeckState(tortoise));

        return new CamiciaResult(STATUS_LOOP, hare.cardsPlayed, hare.tricksCount);
    }

    private static int[] encodeDeck(List<String> cards) {
        int[] encoded = new int[cards.size()];
        for (int i = 0; i < cards.size(); i++) {
            encoded[i] = encodeCard(cards.get(i));
        }
        return encoded;
    }

    private static int encodeCard(String card) {
        return switch (card) {
            case "J" -> 1;
            case "Q" -> 2;
            case "K" -> 3;
            case "A" -> 4;
            default -> 0;
        };
    }

    /**
     * Mutable simulation state holding two player ring buffers, a shared pile buffer,
     * turn ownership, and cumulative counters.
     */
    private static final class GameState {
        private final IntRingBuffer deckA;
        private final IntRingBuffer deckB;
        private final IntRingBuffer pile;
        private boolean playerATurn;
        private int cardsPlayed;
        private int tricksCount;
        private boolean finished;

        GameState(int[] initialA, int[] initialB, int capacity) {
            this.deckA = new IntRingBuffer(capacity);
            this.deckB = new IntRingBuffer(capacity);
            this.pile = new IntRingBuffer(capacity);
            reset(initialA, initialB);
        }

        void reset(int[] initialA, int[] initialB) {
            deckA.load(initialA);
            deckB.load(initialB);
            pile.clear();
            playerATurn = true;
            cardsPlayed = 0;
            tricksCount = 0;
            finished = deckA.isEmpty() || deckB.isEmpty();
        }

        /**
         * Advances the simulation by one complete round (one trick).
         *
         * @return true if either player has won after this round
         */
        boolean stepRound() {
            if (finished) {
                return true;
            }

            pile.clear();
            boolean turnA = playerATurn;
            int pendingPenalty = 0;

            while (true) {
                IntRingBuffer activeDeck = turnA ? deckA : deckB;
                IntRingBuffer opponentDeck = turnA ? deckB : deckA;

                if (activeDeck.isEmpty()) {
                    opponentDeck.appendAllFrom(pile);
                    cardsPlayed += pile.size();
                    tricksCount++;
                    playerATurn = !turnA;
                    finished = deckA.isEmpty() || deckB.isEmpty();
                    return finished;
                }

                int card = activeDeck.poll();
                pile.offer(card);

                if (pendingPenalty > 0) {
                    if (card > 0) {
                        pendingPenalty = card;
                        turnA = !turnA;
                    } else {
                        pendingPenalty--;
                        if (pendingPenalty == 0) {
                            opponentDeck.appendAllFrom(pile);
                            cardsPlayed += pile.size();
                            tricksCount++;
                            playerATurn = !turnA;
                            finished = deckA.isEmpty() || deckB.isEmpty();
                            return finished;
                        }
                    }
                } else {
                    if (card > 0) {
                        pendingPenalty = card;
                    }
                    turnA = !turnA;
                }
            }
        }

        void copyCountersAndTurnFrom(GameState other) {
            this.playerATurn = other.playerATurn;
            this.cardsPlayed = other.cardsPlayed;
            this.tricksCount = other.tricksCount;
            this.finished = other.finished;
        }

        boolean sameDeckState(GameState other) {
            return this.deckA.sameContent(other.deckA) && this.deckB.sameContent(other.deckB);
        }
    }

    /**
     * Fixed-capacity circular buffer backed by a primitive int array.
     */
    private static final class IntRingBuffer {
        private final int[] data;
        private int head;
        private int tail;
        private int size;

        IntRingBuffer(int capacity) {
            this.data = new int[Math.max(1, capacity)];
        }

        void clear() {
            head = 0;
            tail = 0;
            size = 0;
        }

        void load(int[] values) {
            clear();
            for (int value : values) {
                offer(value);
            }
        }

        boolean isEmpty() {
            return size == 0;
        }

        int size() {
            return size;
        }

        void offer(int value) {
            data[tail] = value;
            tail = (tail + 1) % data.length;
            size++;
        }

        int poll() {
            int value = data[head];
            head = (head + 1) % data.length;
            size--;
            return value;
        }

        void appendAllFrom(IntRingBuffer source) {
            int count = source.size;
            int idx = source.head;
            for (int i = 0; i < count; i++) {
                offer(source.data[idx]);
                idx = (idx + 1) % source.data.length;
            }
        }

        boolean sameContent(IntRingBuffer other) {
            if (this.size != other.size) {
                return false;
            }
            int idxA = this.head;
            int idxB = other.head;
            for (int i = 0; i < size; i++) {
                if (this.data[idxA] != other.data[idxB]) {
                    return false;
                }
                idxA = (idxA + 1) % this.data.length;
                idxB = (idxB + 1) % other.data.length;
            }
            return true;
        }
    }
}
