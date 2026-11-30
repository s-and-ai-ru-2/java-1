import java.util.ArrayList;
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Predicate;

class ListOps {

    static <T> List<T> append(final List<T> list1, final List<T> list2) {
        final List<T> result = new ArrayList<>();
        result.addAll(list1);
        result.addAll(list2);
        return result;
    }

    static <T> List<T> concat(final List<List<T>> listOfLists) {
        final List<T> result = new ArrayList<>();
        listOfLists.forEach(result::addAll);
        return result;
    }

    static <T> List<T> filter(final List<T> list, Predicate<T> predicate) {
        final List<T> result = new ArrayList<>();
        for (T item : list) {
            if (predicate.test(item)) {
                result.add(item);
            }
        }
        return result;
    }

    static <T> int size(final List<T> list) {
        return list.size();
    }

    static <T, U> List<U> map(final List<T> list, Function<T, U> transform) {
        final List<U> result = new ArrayList<>();
        for (T item : list) {
            result.add(transform.apply(item));
        }
        return result;
    }

    static <T> List<T> reverse(final List<T> list) {
        final List<T> result = new ArrayList<>();
        for (int i = list.size() - 1; i >= 0; i--) {
            result.add(list.get(i));
        }
        return result;
    }

    // Invariant: Fold left processes elements in forward sequential order (from index 0 to size - 1),
    // iteratively accumulating intermediate state using the binary accumulator function.
    static <T, U> U foldLeft(final List<T> list, final U initial, final BiFunction<U, T, U> accumulatorFunction) {
        U accumulator = initial;

        for (T item : list) {
            accumulator = accumulatorFunction.apply(accumulator, item);
        }

        return accumulator;
    }

    // Invariant: Fold right processes elements in reverse sequential order (from index size - 1 down to 0),
    // applying the element to the accumulator to guarantee right-associative evaluation.
    static <T, U> U foldRight(final List<T> list, final U initial, final BiFunction<T, U, U> accumulatorFunction) {
        U accumulator = initial;

        for (int i = list.size() - 1; i >= 0; i--) {
            accumulator = accumulatorFunction.apply(list.get(i), accumulator);
        }

        return accumulator;
    }

    private ListOps() {
        // No instances.
    }

}
