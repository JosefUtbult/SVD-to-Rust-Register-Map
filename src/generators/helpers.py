# Filter out a group by name
def get_group(group_name, data):
    return list(filter(lambda group: group['name'] == group_name, data['groups']))[0]


# Pads lines by splitting them using the split character and inserting
# spaces so that all lines are symmetrical
def format_lines(lines, split, max_length = -1, comment = None, spaces_before = True):
    max_length_found = 0;
    for line in lines:
        if comment and comment in line:
            continue
        try:
            head, tail = line.split(split)
        except ValueError:
            continue

        max_length_found = max(max_length_found, len(head))

    if max_length > 0:
        max_length_found = min(max_length_found, max_length)

    for index in range(len(lines)):
        if comment and comment in lines[index]:
            continue

        try:
            head, tail = lines[index].split(split)
        except ValueError:
            continue

        if len(head) == max_length_found:
            continue

        spaces = max_length_found - len(head);

        if spaces_before:
            head += ' ' * spaces + split
        else:
            head += split + ' ' * spaces

        lines[index] = head + tail


# Pad all hex addresses to the same number of digits
def pad_hex_addresses(data):
    def recursivly_find_address(instance, on_address):
        if type(instance) is dict:
            for key in instance:
                if key == 'address':
                    res = on_address(instance[key])
                    if not res is None:
                        instance[key] = res

                else:
                    recursivly_find_address(instance[key], on_address)

        elif type(instance) is list:
            for item in instance:
                recursivly_find_address(item, on_address)

    all_addresses = []
    recursivly_find_address(
        data,
        lambda address: all_addresses.append(address)
    )

    max_digit_length = max(len(address) for address in all_addresses) - 2

    def pad_address_instance(address):
        try:
            _, tail = address.split("0x")
        except ValueError:
            print(f'Warning: Non-hex address "{address}" found')
            return

        additional_zeros = max_digit_length - len(tail)
        return "0x" + '0' * additional_zeros + tail

    recursivly_find_address(
        data,
        pad_address_instance
    )


def shorten_description(description, character_count):
    if len(description) <= character_count:
        return description

    words = description.split()
    description = words[0]
    for word in words[1:]:
        if (len(description) + len(word)) > character_count:
            break;

        description += f' {word}'

    if '.' in description:
        return description.rsplit('.', 1)[0]

    return description + "..."
