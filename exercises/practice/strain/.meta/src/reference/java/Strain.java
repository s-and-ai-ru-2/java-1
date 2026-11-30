import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

public class Strain {

    /**
     * Complexity Invariant:
     * Time Complexity: O(N) where N = collection.size(). The predicate is evaluated
     * exactly once per element in sequential iteration order.
     * Space Complexity: O(K) auxiliary space where K <= N is the number of elements
     * satisfying the predicate retained in the returned ArrayList.
     */
    public static <T> List<T> keep(List<T> collection, Predicate<T> predicate) {
        return filter(collection, predicate);
    }

    public static <T> List<T> discard(List<T> collection, Predicate<T> predicate) {
        return filter(collection, predicate.negate());
    }

    public static <T> List<T> filter(List<T> collection, Predicate<T> predicate) {
        List<T> filteredCollection = new ArrayList<>();

        for (T item : collection) {
            if (predicate.test(item)) {
                filteredCollection.add(item);
            }
        }

        return filteredCollection;
    }
}
