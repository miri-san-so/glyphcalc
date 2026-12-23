"""A small reduced, ordered multi-valued decision diagram (MDD) package over decimal digit variables.

Every variable ranges over 0..9. Nodes are hash-consed (one node per (variable, children) tuple) and
reduced (a node whose ten children are equal is never created), so two Boolean functions are equal
if and only if they have the same node id: equivalence checking is a pointer comparison. This is
the canonicity theorem of ordered decision diagrams (Bryant 1986; Srinivasan et al. 1990 for MDDs).

Node 0 is FALSE, node 1 is TRUE. Variable 0 is the top of the order.

A "partition" (used for integer-valued functions such as a column sum) is a dict value -> guard
whose guards are pairwise disjoint.
"""

import proof_constants as pc

FALSE = pc.NODE_FALSE
TRUE = pc.NODE_TRUE
TERMINAL_LEVEL = 1 << 30


class MddManager:
    """Owns the unique table and the operation caches of one family of MDDs."""

    def __init__(self, variable_count):
        """Create a manager.

        Args:
            variable_count: number of digit variables (levels 0..variable_count-1).
        """
        try:
            self.variable_count = variable_count
            self.levels = [TERMINAL_LEVEL, TERMINAL_LEVEL]
            self.children = [None, None]
            self.unique = {}
            self.and_cache = {}
            self.or_cache = {}
            self.not_cache = {}
        except Exception as error:
            raise RuntimeError(f"MddManager init failed: {error}") from error

    def node_count(self):
        """Return the number of nodes ever created (terminals included)."""
        try:
            return len(self.levels)
        except Exception as error:
            raise RuntimeError(f"node_count failed: {error}") from error

    def make(self, level, children):
        """Return the reduced, hash-consed node (level, children).

        Args:
            level: variable index.
            children: tuple of ten node ids (one per digit value).
        """
        try:
            first = children[0]
            if all(child == first for child in children):
                return first
            key = (level, children)
            node = self.unique.get(key)
            if node is None:
                node = len(self.levels)
                self.levels.append(level)
                self.children.append(children)
                self.unique[key] = node
            return node
        except Exception as error:
            raise RuntimeError(f"make failed: {error}") from error

    def variable_equals(self, level, value):
        """Return the node of the predicate ``x_level == value``.

        Args:
            level: variable index.
            value: digit 0..9.
        """
        try:
            return self.make(level, tuple(TRUE if digit == value else FALSE for digit in range(pc.RADIX)))
        except Exception as error:
            raise RuntimeError(f"variable_equals failed: {error}") from error

    def cofactor(self, node, level):
        """Return the ten cofactors of ``node`` with respect to the variable at ``level``.

        Args:
            node: node id.
            level: a level at or above the node's own level.
        """
        try:
            if self.levels[node] == level:
                return self.children[node]
            return (node,) * pc.RADIX
        except Exception as error:
            raise RuntimeError(f"cofactor failed: {error}") from error

    def conjunction(self, left, right):
        """Return left AND right.

        Args:
            left: node id.
            right: node id.
        """
        try:
            if left == FALSE or right == FALSE:
                return FALSE
            if left == TRUE:
                return right
            if right == TRUE or left == right:
                return left
            key = (left, right) if left < right else (right, left)
            cached = self.and_cache.get(key)
            if cached is not None:
                return cached
            level = min(self.levels[left], self.levels[right])
            left_children = self.cofactor(left, level)
            right_children = self.cofactor(right, level)
            result = self.make(level, tuple(self.conjunction(left_child, right_child)
                                            for left_child, right_child in zip(left_children, right_children)))
            self.and_cache[key] = result
            return result
        except Exception as error:
            raise RuntimeError(f"conjunction failed: {error}") from error

    def disjunction(self, left, right):
        """Return left OR right.

        Args:
            left: node id.
            right: node id.
        """
        try:
            if left == TRUE or right == TRUE:
                return TRUE
            if left == FALSE:
                return right
            if right == FALSE or left == right:
                return left
            key = (left, right) if left < right else (right, left)
            cached = self.or_cache.get(key)
            if cached is not None:
                return cached
            level = min(self.levels[left], self.levels[right])
            left_children = self.cofactor(left, level)
            right_children = self.cofactor(right, level)
            result = self.make(level, tuple(self.disjunction(left_child, right_child)
                                            for left_child, right_child in zip(left_children, right_children)))
            self.or_cache[key] = result
            return result
        except Exception as error:
            raise RuntimeError(f"disjunction failed: {error}") from error

    def negation(self, node):
        """Return NOT node.

        Args:
            node: node id.
        """
        try:
            if node == FALSE:
                return TRUE
            if node == TRUE:
                return FALSE
            cached = self.not_cache.get(node)
            if cached is not None:
                return cached
            result = self.make(self.levels[node], tuple(self.negation(child) for child in self.children[node]))
            self.not_cache[node] = result
            self.not_cache[result] = node
            return result
        except Exception as error:
            raise RuntimeError(f"negation failed: {error}") from error

    def difference(self, left, right):
        """Return left AND NOT right.

        Args:
            left: node id.
            right: node id.
        """
        try:
            if right == FALSE or left == FALSE:
                return left
            return self.conjunction(left, self.negation(right))
        except Exception as error:
            raise RuntimeError(f"difference failed: {error}") from error

    def disjunction_all(self, nodes):
        """Return the OR of an iterable of nodes (FALSE when empty).

        Args:
            nodes: iterable of node ids.
        """
        try:
            result = FALSE
            for node in nodes:
                result = self.disjunction(result, node)
                if result == TRUE:
                    return TRUE
            return result
        except Exception as error:
            raise RuntimeError(f"disjunction_all failed: {error}") from error

    def conjunction_all(self, nodes):
        """Return the AND of an iterable of nodes (TRUE when empty).

        Args:
            nodes: iterable of node ids.
        """
        try:
            result = TRUE
            for node in nodes:
                result = self.conjunction(result, node)
                if result == FALSE:
                    return FALSE
            return result
        except Exception as error:
            raise RuntimeError(f"conjunction_all failed: {error}") from error

    def evaluate(self, node, assignment):
        """Return the truth value of ``node`` under a full assignment.

        Args:
            node: node id.
            assignment: sequence of digit values indexed by level.
        """
        try:
            while node > TRUE:
                node = self.children[node][assignment[self.levels[node]]]
            return node == TRUE
        except Exception as error:
            raise RuntimeError(f"evaluate failed: {error}") from error

    def satisfying_count(self, node):
        """Return the number of full assignments (of all variables) that satisfy ``node``.

        Args:
            node: node id.
        """
        try:
            memo = {}

            def count_from(current):
                """Return the count below ``current`` scaled to the levels from its own level down.

                Args:
                    current: node id.
                """
                try:
                    if current == FALSE:
                        return 0, self.variable_count
                    if current == TRUE:
                        return 1, self.variable_count
                    if current in memo:
                        return memo[current], self.levels[current]
                    level = self.levels[current]
                    total = 0
                    for child in self.children[current]:
                        child_count, child_level = count_from(child)
                        total += child_count * pc.RADIX ** (child_level - level - 1)
                    memo[current] = total
                    return total, level
                except Exception as error:
                    raise RuntimeError(f"count_from failed: {error}") from error

            count, level = count_from(node)
            return count * pc.RADIX ** level
        except Exception as error:
            raise RuntimeError(f"satisfying_count failed: {error}") from error

    def one_assignment(self, node):
        """Return one satisfying full assignment of ``node`` (unconstrained digits are 0), or None.

        Args:
            node: node id.
        """
        try:
            if node == FALSE:
                return None
            assignment = [0] * self.variable_count
            while node > TRUE:
                level = self.levels[node]
                for value, child in enumerate(self.children[node]):
                    if child != FALSE:
                        assignment[level] = value
                        node = child
                        break
            return assignment
        except Exception as error:
            raise RuntimeError(f"one_assignment failed: {error}") from error

    def reachable_size(self, roots):
        """Return the number of distinct non-terminal nodes reachable from ``roots``.

        Args:
            roots: iterable of node ids.
        """
        try:
            seen = set()
            stack = [root for root in roots if root > TRUE]
            while stack:
                node = stack.pop()
                if node in seen:
                    continue
                seen.add(node)
                stack.extend(child for child in self.children[node] if child > TRUE and child not in seen)
            return len(seen)
        except Exception as error:
            raise RuntimeError(f"reachable_size failed: {error}") from error


def partition_constant(value):
    """Return the partition of a constant integer function.

    Args:
        value: the constant.
    """
    try:
        return {value: TRUE}
    except Exception as error:
        raise RuntimeError(f"partition_constant failed: {error}") from error


def partition_of_variable(manager, level):
    """Return the partition {digit: x_level == digit} of one digit variable.

    Args:
        manager: MddManager.
        level: variable index.
    """
    try:
        return {digit: manager.variable_equals(level, digit) for digit in range(pc.RADIX)}
    except Exception as error:
        raise RuntimeError(f"partition_of_variable failed: {error}") from error


def partition_combine(manager, function, *partitions):
    """Return the partition of function(v1, v2, ...) given partitions of v1, v2, ...

    Args:
        manager: MddManager.
        function: Python function of the values.
        partitions: partitions (dict value -> guard).
    """
    try:
        result = {}
        frontier = [((), TRUE)]
        for partition in partitions:
            next_frontier = []
            for values, guard in frontier:
                for value, value_guard in partition.items():
                    joint = manager.conjunction(guard, value_guard)
                    if joint != FALSE:
                        next_frontier.append((values + (value,), joint))
            frontier = next_frontier
        for values, guard in frontier:
            output = function(*values)
            result[output] = manager.disjunction(result.get(output, FALSE), guard)
        return result
    except Exception as error:
        raise RuntimeError(f"partition_combine failed: {error}") from error


def column_digit(value):
    """Return the digit a column keeps (value mod 10; Python's floor modulo, so 0..9 for negatives too).

    Args:
        value: integer column total.
    """
    try:
        return value % pc.RADIX
    except Exception as error:
        raise RuntimeError(f"column_digit failed: {error}") from error


def column_carry(value):
    """Return the carry a column passes on (floor division by 10: -1 is a borrow).

    Args:
        value: integer column total.
    """
    try:
        return value // pc.RADIX
    except Exception as error:
        raise RuntimeError(f"column_carry failed: {error}") from error


def summed(*values):
    """Return the sum of the values (a partition_combine function).

    Args:
        values: integers.
    """
    try:
        return sum(values)
    except Exception as error:
        raise RuntimeError(f"summed failed: {error}") from error


def negated(value):
    """Return -value (a partition_combine function).

    Args:
        value: integer.
    """
    try:
        return -value
    except Exception as error:
        raise RuntimeError(f"negated failed: {error}") from error


def signed_partition(manager, partition, sign):
    """Return the partition of sign * value.

    Args:
        manager: MddManager.
        partition: partition of value.
        sign: +1 or -1.
    """
    try:
        return partition if sign > 0 else partition_combine(manager, negated, partition)
    except Exception as error:
        raise RuntimeError(f"signed_partition failed: {error}") from error
