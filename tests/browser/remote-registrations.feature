Feature: Manage remote registrations in Fleet
  As a NeoCloud operator, I want to manage remote registrations and understand which capabilities are available.

  Scenario: Unlock and lock a private registry
    Given the installed app is open at the slashless mount
    Then a masked access field hides the saved registry
    When the operator tries an incorrect code and then the valid code
    Then the refusal is announced and the valid code opens the registry
    When the operator locks and reloads the window
    Then the registry stays closed and the browser has no stored code

  Scenario: Open the registry on the private VOS tailnet
    Given the deployment uses private-tailnet access
    When the operator opens Agents
    Then the saved registry opens without asking for an app token
    And an unconfigured registry shows the server's reason and a retry action

  Scenario: Create, edit and remove a remote registration
    Given the operator has access and can choose the registration type
    Then Container and Program show why they are unavailable
    When the operator saves valid remote metadata
    Then the registry shows the new row and preserves the entire address
    When the operator edits it from its information control
    Then the same registration contains the new values after reload
    When the operator cancels removal and then confirms it by name
    Then only the confirmed action removes the registration

  Scenario: Recover or discard a refused registration draft
    Given the operator is editing a remote registration
    When the address includes credentials or the registry refuses a safe save
    Then an error is announced and every draft value is retained
    And the credential-bearing address stays in the browser
    When the operator cancels or presses Escape
    Then the operator can keep editing or discard the draft
    And discarding creates no registration

  Scenario Outline: View the real provider-unavailable state
    Given the operator unlocks the installed app at <width> CSS pixels in <appearance>
    When the operator opens an agent with <input>
    Then the selected registration shows why chat is unavailable beside a disabled composer
    And the list shows No Chats and the page does not overflow
    And the list and detail follow the <layout> layout
    And compact Back returns focus to the agent
    And no chat or execution request is made

    Examples:
      | width | appearance | input    | layout       |
      | 1032  | light      | touch    | side by side |
      | 700   | dark       | keyboard | side by side |
      | 402   | light      | touch    | compact      |
      | 402   | dark       | touch    | compact      |
      | 360   | dark       | touch    | compact      |

  Scenario: Preserve and discard a touch draft at the minimum size
    Given the operator opens the Remote editor at 360 by 420 CSS pixels using touch
    Then Save remains unavailable until required fields are filled
    When the operator enters a long endpoint and work folder
    Then the form stays within the viewport
    When the operator keeps editing and then discards the draft
    Then the endpoint was kept while editing and focus returns to Add Agent after discard

  Scenario: Enforce the limit on the normalized address without trapping legacy metadata
    Given an existing remote registration has a normalized address longer than 2,000 characters
    When the operator attempts to register a Unicode address that expands beyond 2,000 characters
    Then the form refuses it before sending a save request and keeps the draft
    When the operator edits the legacy name and work folder without changing its address
    Then those fields save and the stored address is preserved exactly
