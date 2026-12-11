# Lists

Lists hold collections of items. AgentSpeak doesn't manipulate lists like an imperative language: it uses pattern
matching and recursion.

## Structure

- A list is written between brackets, with its elements separated by commas: `[element1, element2, element3]`.
- A list can be split into its **head** (the first element) and its **tail** (the rest of the list) with the pattern
  `[Head|Tail]`.

## Basic operations

### Accessing the elements

Split the list into its head and its tail:

```text
+!process_list([Head|Tail]) <-
    .print("Processing ", Head);
    !process_list(Tail).
```

### Adding an element

There is no operation to add an element: build a new list and replace the belief that holds it.

```text
+!add_element(Element) : list(List) <-
    -list(List);
    +list([Element|List]).
```

!!! note
    Remove the old belief with `-` and add the new one with `+`. `-+list(...)` doesn't remove the old list: the
    AgentSpeak runtime only replaces beliefs whose arguments are not lists.

### Removing an element

Likewise, replace the belief with a list without the element:

```text
+!remove_first : list([Head|Tail]) <-
    -list([Head|Tail]);
    +list(Tail).
```

## Recursion

To process a list, a plan achieves its own goal with the tail of the list, until the list is empty:

```text
+!process_list([Head|Tail]) <-
    .print(Head);
    !process_list(Tail).

+!process_list([]) <-
    .print("Done").
```

With decomposition, new lists to add or remove elements, and recursion, agents work with collections of data in their
plans.

## Lists from Python

Lists can be set as beliefs from Python too:

```python
agent.bdi.set_belief("list", ["a", "b", "c"])
```

And they travel in [messages](communication.md) between agents.
