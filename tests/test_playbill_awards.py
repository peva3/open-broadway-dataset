from broadway_charts.playbill_awards import parse_awards

PAGE = """
<table class="bsp-table playbill-awards">
  <thead><tr><th class="col-0">Pulitzer Prize</th></tr></thead>
  <tbody>
    <tr><td data-label="Year">1933</td>
        <td data-label="Award">Pulitzer Prize for Drama</td>
        <td data-label="Person"><a title="Maxwell Anderson" href="#">Maxwell Anderson</a></td>
        <td data-label="Status">Winner</td></tr>
  </tbody>
</table>
<table class="bsp-table playbill-awards">
  <thead><tr><th>Drama Desk Award</th></tr></thead>
  <tbody>
    <tr><td data-label="Year">2005</td>
        <td data-label="Award">Outstanding Musical</td>
        <td data-label="Person"></td>
        <td data-label="Status">Nominee</td></tr>
    <tr><td data-label="Year">2005</td>
        <td data-label="Award">Outstanding Actor</td>
        <td data-label="Person"><a title="John Doe" href="#">John Doe</a>
        <a title="Jane Roe" href="#">Jane Roe</a></td>
        <td data-label="Status">Winner</td></tr>
  </tbody>
</table>
<table class="bsp-table playbill-awards">
  <thead><tr><th>Tony Award</th></tr></thead>
  <tbody><tr><td data-label="Year">2005</td>
      <td data-label="Award">Best Musical</td>
      <td data-label="Person"></td>
      <td data-label="Status">Winner</td></tr></tbody>
</table>
"""


def test_parse_keeps_non_tony_awards_and_skips_tony_rows():
    rows = parse_awards(PAGE, "42", "The Play")

    assert [row["recipient"] for row in rows] == [
        "Maxwell Anderson",
        "The Play",
        "John Doe",
        "Jane Roe",
    ]
    assert [row["result"] for row in rows] == ["won", "nominated", "won", "won"]
    assert rows[1]["recipient_type"] == "show"
    assert rows[0]["award"] == "Pulitzer Prize"
    assert rows[0]["category"] == "Pulitzer Prize for Drama"
    assert rows[1]["award"] == "Drama Desk Award"
    assert rows[1]["category"] == "Outstanding Musical"
    assert all("tony" not in row["award"].lower() for row in rows)
    assert len({row["id"] for row in rows}) == 4


def test_award_ids_are_unique_when_one_award_has_many_winners():
    page = """
<table class="bsp-table playbill-awards">
  <thead><tr><th>Theatre World Award</th></tr></thead>
  <tbody>
    <tr><td data-label="Year">1947</td><td data-label="Award">Theatre World Award</td>
        <td data-label="Person"><a title="James Mitchell" href="#">James Mitchell</a></td>
        <td data-label="Status">Winner</td></tr>
    <tr><td data-label="Year">1947</td><td data-label="Award">Theatre World Award</td>
        <td data-label="Person"><a title="George Keane" href="#">George Keane</a></td>
        <td data-label="Status">Winner</td></tr>
  </tbody>
</table>
"""
    rows = parse_awards(page, "3687", "Brigadoon")

    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids)) == 2
